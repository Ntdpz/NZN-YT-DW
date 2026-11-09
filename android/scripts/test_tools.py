import importlib.util, struct, unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location('tools_audit', Path(__file__).with_name('tools.py'))
tools = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tools)

class NativeAuditTest(unittest.TestCase):
    def data(self, align, offset=0, vaddr=0):
        data = bytearray(120)
        data[:6] = b'\x7fELF\x02\x01'
        struct.pack_into('<H', data, 18, 183)
        struct.pack_into('<Q', data, 32, 64)
        struct.pack_into('<HH', data, 54, 56, 1)
        struct.pack_into('<IIQQQQQQ', data, 64, 1, 5, offset, vaddr, 0, 1, 1, align)
        return data
    def test_nested_library_alignment_gate(self):
        self.assertFalse(tools.elf(self.data(4096))['static_16k'])
        self.assertTrue(tools.elf(self.data(16384))['static_16k'])
        self.assertFalse(tools.elf(self.data(16384, 4096, 0))['static_16k'])
    def test_archive_paths(self):
        for name in ('../outside', '/outside', 'usr/../../bad', 'C:/bad', 'usr\\bad'):
            with self.assertRaises(ValueError): tools.validate_member(name)
        tools.validate_member('usr/lib/libpython.so')

if __name__ == '__main__': unittest.main()
