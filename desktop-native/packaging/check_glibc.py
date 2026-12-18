"""Check required ELF symbol versions against Realm's Linux compatibility floor."""

import argparse
from pathlib import Path
import struct


MACHINES = {'amd64': 62, 'arm64': 183}  # ELF e_machine


def requirements(path, arch=None):
    """Read ELF64 little-endian version needs, ignoring exported versions."""
    with path.open('rb') as stream:
        header = stream.read(64)
        if not header.startswith(b'\x7fELF'):
            return
        if len(header) != 64 or header[4:6] != b'\x02\x01':
            raise ValueError(f'Unsupported ELF format in {path.name}')
        if arch and struct.unpack_from('<H', header, 18)[0] != MACHINES[arch]:
            raise ValueError(f'{path.name} is not an {arch} binary')
        table, = struct.unpack_from('<Q', header, 40)
        size, count = struct.unpack_from('<HH', header, 58)
        if not table or size != 64 or not count:
            raise ValueError(f'Missing ELF section table in {path.name}')
        stream.seek(table)
        sections = list(struct.iter_unpack('<IIQQQQIIQQ', stream.read(size * count)))
        for section in sections:
            if section[1] != 0x6ffffffe:  # SHT_GNU_verneed
                continue
            strings = sections[section[6]]
            stream.seek(strings[4])
            names = stream.read(strings[5])
            stream.seek(section[4])
            data = stream.read(section[5])
            pos = 0
            while True:
                _, entries, _, aux, following = struct.unpack_from('<HHIII', data, pos)
                offset = pos + aux
                for _ in range(entries):
                    _, _, _, start, step = struct.unpack_from('<IHHII', data, offset)
                    name = names[start:names.index(b'\0', start)]
                    if name.startswith(b'GLIBC_') and name[6:7].isdigit():
                        yield tuple(map(int, name[6:].split(b'.')))
                    offset += step
                if not following:
                    break
                pos += following


def check(root, floor, arch=None):
    failures = []
    scanned = 0
    for path in sorted(root.rglob('*')):
        if path.is_symlink() or not path.is_file():
            continue
        required = max(requirements(path, arch), default=None)
        if required:
            scanned += 1
            if required > floor:
                version = '.'.join(map(str, required))
                failures.append(f'{path.relative_to(root)} requires glibc {version}')
    if not scanned:
        raise ValueError('No versioned glibc dependencies found')
    print(f'Checked {scanned} binaries with glibc requirements')
    return failures


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('floor', help='Oldest supported glibc version')
    parser.add_argument('--arch', choices=MACHINES)
    args = parser.parse_args()
    errors = check(args.root, tuple(map(int, args.floor.split('.'))), args.arch)
    if errors:
        raise SystemExit('\n'.join(errors))
