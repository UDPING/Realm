"""Small ELF fixtures for the Linux packaging compatibility gate."""
from pathlib import Path
import struct
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'packaging'))
from check_glibc import check


def binary(machine=62):
    # A symbol version exported by this library must not count as a dependency.
    strings = b'\0GLIBC_2.9\0GLIBC_2.39\0GLIBC_2.44\0GCC_12.0\0'
    header = bytearray(64)
    header[:6] = b'\x7fELF\x02\x01'
    struct.pack_into('<H', header, 18, machine)
    struct.pack_into('<Q', header, 40, 64)
    struct.pack_into('<HH', header, 58, 64, 3)
    def section(kind, offset, length, link):
        return struct.pack('<IIQQQQIIQQ', 0, kind, 0, 0, offset, length, link, 0, 0, 0)
    def auxiliary(name, step):
        return struct.pack('<IHHII', 0, 0, 0, strings.index(name), step)
    needs = (struct.pack('<HHIII', 1, 2, 0, 16, 48)
             + auxiliary(b'GLIBC_2.9', 16) + auxiliary(b'GCC_', 0)
             + struct.pack('<HHIII', 1, 1, 0, 16, 0) + auxiliary(b'GLIBC_2.39', 0))
    return (header + bytes(64) + section(3, 256, len(strings), 0)
            + section(0x6ffffffe, 256 + len(strings), len(needs), 1) + strings + needs)


class LinuxCompatibility(unittest.TestCase):
    def test_version_boundary(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / 'lib.so').write_bytes(binary())
            (root / 'alias').symlink_to('lib.so')
            (root / 'notes').write_text('GLIBC_2.44')
            self.assertEqual(check(root, (2, 39)), [])
            self.assertEqual(check(root, (2, 36)), ['lib.so requires glibc 2.39'])

    def test_mixed_architecture_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / 'Realm').write_bytes(binary(183))
            self.assertEqual(check(root, (2, 39), 'arm64'), [])
            (root / 'node').write_bytes(binary(62))
            with self.assertRaisesRegex(ValueError, 'node is not an arm64 binary'):
                check(root, (2, 39), 'arm64')
            with self.assertRaisesRegex(ValueError, 'Realm is not an amd64 binary'):
                check(root, (2, 39), 'amd64')

    def test_empty_and_unknown_formats_fail_closed(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with self.assertRaises(ValueError):
                check(root, (2, 39))
            (root / 'unknown').write_bytes(b'\x7fELF\x01\x02')
            with self.assertRaises(ValueError):
                check(root, (2, 39))


if __name__ == '__main__':
    unittest.main()
