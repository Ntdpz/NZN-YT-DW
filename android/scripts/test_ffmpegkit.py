"""Regression: 16 KB alignment alone does not prove that RELRO pages are mapped."""
import struct, unittest
from ffmpegkit import relro
from tools import elf

class RelroTest(unittest.TestCase):
    def image(self, relro_size):
        data = bytearray(176)
        data[:6] = b'\x7fELF\x02\x01'
        struct.pack_into('<Q', data, 32, 64)
        struct.pack_into('<HH', data, 54, 56, 2)
        struct.pack_into('<IIQQQQQQ', data, 64, 1, 6, 0, 0, 0, 0x4000, 0x4000, 0x4000)
        struct.pack_into('<IIQQQQQQ', data, 120, 0x6474e552, 4, 0x3000, 0x3000, 0, relro_size, relro_size, 1)
        return data
    def test_aligned_elf_with_relro_past_mapped_pages_is_rejected(self):
        data = self.image(0x2000)
        self.assertTrue(elf(data)['static_16k'])
        self.assertFalse(relro(data)[0]['mapped_16k'])
        self.assertTrue(relro(self.image(0x1000))[0]['mapped_16k'])

if __name__ == '__main__': unittest.main()
