"""Exercise an installed native runner using only its retained disc and fresh private test data."""
import argparse
import hashlib
import os
from pathlib import Path
import re
import subprocess
import tempfile


def verify(region, parent, fortress_recording=None):
    region = region.resolve()
    game = region / 'games/contra'
    runner = region / 'build/native-contra/ps2run.exe'
    if not runner.is_file() or not (region / 'ready').is_file():
        raise ValueError('Provide the installed SLUS-20306 directory containing the ready marker.')
    digest = hashlib.sha256((game / 'disc/SLUS_203.06').read_bytes()).hexdigest()
    if digest != '5a4d5eff9a63f4de2d968ca8ac71010ca17ee3d4688649f1c991562ffced8e03':
        raise ValueError('The retained boot executable differs from SLUS-20306 USA.')
    parent.mkdir(parents=True, exist_ok=True)
    output = Path(tempfile.mkdtemp(prefix='contra-play-', dir=parent.resolve()))
    env = dict(os.environ, SDL_AUDIODRIVER='dummy', CONTRA_NO_AUDIO='1')
    for key in ('PS2_VU_RECORD', 'PS2_VU0_RECORD', 'PS2_DUMP_AUDIO', 'PS2_AUDIO_DUMP'):
        env.pop(key, None)
    print('Private verification files:', output, flush=True)

    def run(name, stop, presses=(), port2=(), *, card=None, capture=(), save=None, load=None):
        dest = output / name
        dest.mkdir()
        misses = dest / 'misses.txt'
        cmd = [runner, '--disc', game / 'disc.iso', '--game-dir', game, '--no-record', '--rtc', '1700000000',
               '--memcard', card or dest / 'test.ps2', '--frames', stop, '--misses', misses,
               '--frames-dir', dest, '--frame-every', '0']
        for frame in capture:
            cmd.extend(('--frame-at', frame))
        if save:
            cmd.extend(('--save-state', f'{save}:{dest / "checkpoint.state"}'))
        if load:
            cmd.extend(('--load-state', load))
        for prefix, inputs in (('', presses), ('p2:', port2)):  # p2: the runtime's second controller
            for event in inputs:
                cmd.extend(('--press', prefix + event))
        log = dest / 'run.log'
        with log.open('wb') as stream:
            result = subprocess.run(list(map(str, cmd)), cwd=dest, env=env, stdout=stream, stderr=subprocess.STDOUT)
        report = log.read_text(encoding='utf-8', errors='replace')
        if result.returncode or f'[ee] stopped after {stop} frames' not in report or (misses.exists() and misses.read_text().strip()):
            raise RuntimeError(f'{name} stopped before its checkpoint or missed a native entry. See {log}')
        for frame in capture:
            pixels = (dest / f'frame_{frame:05}.ppm').read_bytes()
            if not pixels.startswith(b'P6\n') or len(set(pixels.split(b'\n', 3)[-1])) < 4:
                raise RuntimeError(f'Expected a rendered image at frame {frame} in {dest}.')
        if save and not (dest / 'checkpoint.state').is_file():
            raise RuntimeError(f'Missing checkpoint in {dest}')
        print(f'{name} reached frame {stop}', flush=True)
        return dest, report

    title = ['600:start', '900:cross', '1650:cross']
    base, _ = run('fortress', 2800, title + ['2400:right+square:180', '2660:r2+up+square:115'],
                  capture=[2760], save=2610)
    resumed, _ = run('quick-load', 2800, ['2660:r2+up+square:115'], capture=[2760], load=base / 'checkpoint.state')
    frame = 'frame_02760.ppm'
    if (base / frame).read_bytes() != (resumed / frame).read_bytes():
        raise RuntimeError('The replay after loading the quick state produced a different gameplay picture.')
    run('co-op', 3250, ['600:start', '855:down', '930:cross', '1430:cross', '2150:right+square:680', '3000:l1+circle:110'],
        ['2330:left+up+square:180', '2600:r2+square+up:320', '3100:cross+right:78'], capture=[2800, 3180])

    card = output / 'test-memory-card.ps2'
    opts = ['600:start', '840:down', '900:down', '950:cross']
    save_route = ['1330:down', '1380:down', '1430:down', '1480:down', '1540:cross', '1680:down',
                  '1740:cross', '2000:left', '2070:cross', '2370:cross', '2600:up', '2700:cross',
                  '3380:up', '3500:cross', '3880:up', '3980:cross']
    _, wrote = run('card-save', 4400, opts + save_route, card=card, capture=[4200])
    if card.stat().st_size != 8650752 or not re.search(r', [1-9]\d* page writes', wrote):
        raise RuntimeError('The in-game Save did not write a formatted memory card.')
    load_route = ['1210:down', '1260:down', '1310:down', '1360:down', '1450:cross', '1660:cross', '1930:up', '1990:cross']
    _, read = run('card-load', 2380, opts + load_route, card=card, capture=[2280])
    reads = [int(n) for n in re.findall(r'(\d+) page reads,', read)]
    if max(reads, default=0) < 16:
        raise RuntimeError('The fresh process did not read the saved memory card.')
    print('The gameplay frame matched after a state restore. The fresh process read the formatted memory card.')
    if fortress_recording:
        dest = output / 'fortress-boss'
        dest.mkdir()
        frames = {33600: 'a4e03c1506d9e96ef6409289f7f3ae2b2d056e9b0c81d289ff0a7060223dbd2b',
                  36000: 'a8e2ecde40ea614c170881f4d48f9d2bfb2e8622b32a2fcf01ad34df9d2c2ba9'}
        command = [runner, '--disc', game / 'disc.iso', '--game-dir', game, '--memcard', dest / 'test.ps2',
                   '--misses', dest / 'misses.txt', '--replay', fortress_recording.resolve(), '--no-record',
                   '--frames-dir', dest, '--frame-every', '0', '--frames', '36102']
        for frame in frames:
            command.extend(('--frame-at', str(frame)))
        with (dest / 'run.log').open('wb') as log:
            subprocess.run(command, cwd=dest, env=env, stdout=log, stderr=subprocess.STDOUT, check=True)
        for frame, digest in frames.items():
            if hashlib.sha256((dest / f'frame_{frame:05}.ppm').read_bytes()).hexdigest() != digest:
                raise RuntimeError(f'The Fortress boss or mission map differs at field {frame}. See {dest}')
        missed = dest / 'misses.txt'
        if missed.exists() and missed.read_text().strip():
            raise RuntimeError(f'Fortress called an untranslated entry. See {missed}')
        print('The cold-boot recording defeated the Fortress boss and reached the Train selection with matching pictures.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('region', type=Path, help='installed SLUS-20306 folder')
    parser.add_argument('--output', type=Path, default=Path('work/verification'))
    parser.add_argument('--fortress-recording', type=Path, help='also verify the private power-on Fortress completion recording')
    options = parser.parse_args()
    verify(options.region, options.output, options.fortress_recording)
