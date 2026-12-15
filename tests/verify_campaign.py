"""Replay the local Normal campaign fixture against an installed Windows player on mute."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import tempfile


def ee_memory(state, original):
    table = struct.unpack_from('<I', original, 28)[0]
    count = struct.unpack_from('<H', original, 44)[0]
    segments = (struct.unpack_from('<8I', original, table + 32 * i) for i in range(count))
    _, offset, address, *_ = next(row for row in segments if row[0] == 1)
    delta = 0x12000
    anchor = original[offset + delta:offset + delta + 256]
    where = state.find(anchor)
    start = where - address - delta
    if start < 0 or state.find(anchor, where + 1) >= 0 or start + 0x2000000 > len(state):
        raise ValueError('The checkpoint does not contain the expected USA EE memory.')
    return start


def outcome(state, base):
    return {
        'mission': struct.unpack_from('<i', state, base + 0x9124f4)[0],
        'grades': list(struct.unpack_from('<7i', state, base + 0x9124f8)),
        'hit': struct.unpack_from('<i', state, base + 0x912514)[0],
        'lives': state[base + 0x9128c0],
        'score': struct.unpack_from('<I', state, base + 0x9128c4)[0],
    }


def verify(region, fixture, through, parent, resume=None):
    region = region.resolve()
    game = region / 'games/contra'
    runner = region / 'build/native-contra/ps2run.exe'
    original = (game / 'disc/SLUS_203.06').read_bytes()
    if hashlib.sha256(original).hexdigest() != '5a4d5eff9a63f4de2d968ca8ac71010ca17ee3d4688649f1c991562ffced8e03':
        raise ValueError('This recording needs the USA SLUS-20306 boot executable.')
    data = json.loads(fixture.read_text(encoding='utf-8'))
    stages = data['segments']
    names = [row['name'] for row in stages]
    if len(set(names)) != len(names) or any(not re.fullmatch(r'[A-Za-z0-9_-]+', name) for name in names):
        raise ValueError('Campaign segments need unique names containing letters, digits, underscores or hyphens.')
    if (through and through not in names) or (resume and resume[0] not in names):
        raise ValueError('The requested campaign segment is absent from the fixture.')
    parent.mkdir(parents=True, exist_ok=True)
    dest = Path(tempfile.mkdtemp(prefix='campaign-', dir=parent.resolve()))
    env = dict(os.environ, CONTRA_NO_AUDIO='1', SDL_AUDIODRIVER='dummy')
    for key in ('PS2_VU_RECORD', 'PS2_VU0_RECORD', 'PS2_DUMP_AUDIO', 'PS2_AUDIO_HEARD'):
        env.pop(key, None)
    card = dest / 'campaign.ps2'
    previous, following = dest / 'current.state', dest / 'next.state'
    stock_file = dest / 'extra-lives.txt'
    stock_file.write_text('1 009128c0 1 63\n', encoding='ascii')
    print('Muted campaign replay:', dest, flush=True)
    first = 0
    if resume:
        name, path = resume
        first = names.index(name) + 1
        state = Path(path).read_bytes()
        if outcome(state, ee_memory(state, original)) != stages[first - 1]['outcome']:
            raise ValueError('The supplied checkpoint has a different campaign result.')
        previous.write_bytes(state)
        print(f'Resuming after {name}.', flush=True)
    for index, row in enumerate(stages[first:], first):
        name, end = row['name'], int(row['end'])
        folder = dest / f'{index + 1:02d}-{name}'
        folder.mkdir()
        if 'stock' in row:
            state = bytearray(previous.read_bytes())
            state[ee_memory(state, original) + 0x9128c0] = row['stock']
            previous.write_bytes(state)
        misses = folder / 'misses.txt'
        stop = end + (3 if 'recording' in row else 2)
        command = [runner, '--disc', game / 'disc.iso', '--game-dir', game, '--no-record', '--rtc', '1700000000',
                   '--memcard', card, '--misses', misses, '--frames', str(stop), '--save-state', f'{end}:{following}',
                   '--frames-dir', folder, '--frame-every', '0']
        if index:
            command += ['--load-state', previous]
        if 'recording' in row:
            recording = fixture.resolve().parent / row['recording']
            if hashlib.sha256(recording.read_bytes()).hexdigest() != row['recording_sha256']:
                raise ValueError('The initial controller recording has changed.')
            command += ['--replay', recording]
        if row.get('replenish'):
            command += ['--patches', stock_file]
        for frame in row.get('pictures', {}):
            command += ['--frame-at', frame]
        for port, spec in row['inputs']:
            if port not in (1, 2):
                raise ValueError('Unknown controller port in the fixture.')
            command += ['--press', spec if port == 1 else 'p2:' + spec]  # p2: the runtime's second controller
        log = folder / 'run.log'
        with log.open('wb') as stream:
            subprocess.run(command, cwd=folder, env=env, stdout=stream, stderr=subprocess.STDOUT, check=True)
        report = log.read_text(encoding='utf-8', errors='replace')
        if not following.is_file() or f'[ee] stopped after {stop} frames' not in report:
            raise RuntimeError(f'{name} stopped before saving its checkpoint at field {end}. See {log}')
        if 'movie' in row and f"\\PSS\\{row['movie']};1 -> found" not in report:
            raise RuntimeError(f"{name} did not find the expected movie {row['movie']}. See {log}")
        if misses.exists() and misses.read_text().strip():
            raise RuntimeError(f'{name} had untranslated EE entries. See {misses}')
        following.replace(previous)
        state = previous.read_bytes()
        actual = outcome(state, ee_memory(state, original))
        if actual != row['outcome']:
            raise RuntimeError(f'{name} diverged at field {end}. Expected {row["outcome"]}, got {actual}. See {folder}')
        for frame, digest in row.get('pictures', {}).items():
            picture = folder / f'frame_{int(frame):05}.ppm'
            if hashlib.sha256(picture.read_bytes()).hexdigest() != digest:
                raise RuntimeError(f'The reference picture differs at field {frame}. See {picture}')
        print(f'{name}: field {end}, mission {actual["mission"] + 1}, hit rate {actual["hit"]}%, grades {actual["grades"]}', flush=True)
        if name == through:
            break


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('region', type=Path)
    parser.add_argument('fixture', type=Path)
    parser.add_argument('--through', help='stop at this named recorded segment')
    parser.add_argument('--resume', nargs=2, metavar=('SEGMENT', 'STATE'), help='resume after this completed segment using a private checkpoint')
    parser.add_argument('--output', type=Path, default=Path('work/verification'))
    args = parser.parse_args()
    verify(args.region, args.fixture, args.through, args.output, args.resume)
