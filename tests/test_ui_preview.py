"""Pure-stdlib pixel renderer and metadata isolation."""
import base64
import struct
import unittest
import zlib
from figure_ledger.preview import SIG, safe_png

def chunk(t,v):
    return struct.pack(">I",len(v))+t+v+struct.pack(">I",zlib.crc32(t+v))

def png(w,h,raw,pre=b"",ctype=2,depth=8,interlace=0):
    head=struct.pack(">IIBBBBB",w,h,depth,ctype,0,0,interlace)
    return SIG+chunk(b"IHDR",head)+pre+chunk(b"IDAT",zlib.compress(raw))+chunk(b"IEND",b"")


class PreviewTests(unittest.TestCase):
    def test_filters_preserve_small_pixels_and_strip_metadata(self):
        # At the first RGB pixel of a single line all five predictors are zero.
        for ft in range(5):
            with self.subTest(ft=ft):
                source=png(1,1,bytes((ft,10,27,56)),chunk(b"tEXt",b"Author\0PRIVATE_NOTE"))
                b=base64.b64decode(safe_png(source))
                self.assertNotIn(b"PRIVATE_NOTE",b)
                self.assertEqual(b[25],6)
                start=b.index(b"IDAT")
                n=struct.unpack(">I",b[start-4:start])[0]
                self.assertEqual(zlib.decompress(b[start+4:start+4+n]),bytes((0,10,27,56,255)))

    def test_declines_unavailable_or_over_budget_previews(self):
        valid=png(1,1,bytes(4))
        for v in (b"not a PNG",valid[:-1],valid+b"junk",png(1,1,bytes(10)),
                  png(1,1,bytes([5,0,0,0])),png(1,1,bytes(4),interlace=1),
                  png(4096,4096,b""),png(1,1,b"",depth=16),png(1,1,bytes(4),chunk(b"tRNS",bytes(6)))):
            with self.subTest(size=len(v)):
                self.assertIsNone(safe_png(v))

    def test_downsamples_to_at_most_320_pixels(self):
        b=base64.b64decode(safe_png(png(640,1,bytes(1+640*3))))
        self.assertEqual(struct.unpack(">II",b[16:24]),(320,1))
