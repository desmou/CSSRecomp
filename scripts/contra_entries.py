"""Find callable routines in the USA ELF, including callbacks registered while loading a mission."""
import struct


def entries(elf):
    # Section geometry is read from the disc, keeping generated code in the private build.
    table = struct.unpack_from("<I", elf, 32)[0]
    stride, count, strings = struct.unpack_from("<3H", elf, 46)
    sections = [struct.unpack_from("<10I", elf, table + i * stride) for i in range(count)]
    names = sections[strings]
    strings = elf[names[4]:names[4] + names[5]]
    text = next(s for s in sections if strings[s[0]:].split(b"\0", 1)[0] == b".text")
    base = text[3]
    words = struct.unpack_from(f"<{text[5] // 4}I", elf, text[4])
    found = set()
    for index, word in enumerate(words):
        # Several mission callbacks allocate a stack frame immediately after the previous routine's
        # tail call. Such starts do not have the preceding "jr ra" that the general scanner looks for.
        if word >> 16 in (0x27bd, 0x67bd) and word & 0x8000 and not word & 0xf:
            found.add(base + index * 4)
        # Leaf callbacks can be passed to the scheduler as absolute addresses assembled in registers.
        if word >> 26 != 0x0f:
            continue
        reg = word >> 16 & 31
        for use in words[index + 1:index + 9]:
            opcode, rs = use >> 26, use >> 21 & 31
            if rs != reg or opcode not in (9, 13, 25):
                continue
            lo = use & 0xffff
            address = ((word & 0xffff) << 16) + (lo - 65536 if opcode != 13 and lo & 0x8000 else lo)
            if base <= address < base + text[5] and address % 8 == 0:
                found.add(address)
    return found
