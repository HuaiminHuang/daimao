import importlib.util
import os
import unittest

from PIL import Image


class PaletteTest(unittest.TestCase):
    def test_jacket_shadow_and_lit_hood_keep_the_same_dye(self):
        from daimao.appearance import recolor

        # The jacket lies entirely in the shadow of the hood. A brightness
        # cutoff leaves a blue seam under the chin and spots across the body.
        rows = [(13, 15, 31, 255), (26, 28, 54, 255), (33, 36, 67, 255),
                (38, 42, 76, 255), (57, 63, 111, 255), (86, 95, 169, 255)]
        strip = Image.new("RGBA", (len(rows), 1))
        strip.putdata(rows)
        for skin, channel in (("mint", 1), ("rose", 0)):
            result = recolor(strip, skin)
            self.assertEqual(result.mode, "RGBA")
            pixels = list(zip(*(band.tobytes() for band in result.split())))
            self.assertTrue(all(c[channel] > c[2] > c[1-channel] for c in pixels))
            self.assertTrue(all(a[channel] < b[channel] for a, b in zip(pixels, pixels[1:])))

    def test_change_violet_fabric_only(self):
        self.assertIsNotNone(importlib.util.find_spec("daimao.appearance"))
        from daimao.appearance import recolor
        pixels = [(82, 72, 164, 131), (25, 21, 47, 255), (252, 233, 200, 255),
                  (24, 155, 207, 255), (108, 119, 195, 0), (224, 224, 230, 255)]
        original = Image.new("RGBA", (6, 1))
        original.putdata(pixels)
        self.assertIs(recolor(original, "original"), original)
        for name, dominant in (("mint", 1), ("rose", 0)):
            result = recolor(original, name)
            color = result.getpixel((0, 0))
            if not isinstance(color, tuple) or len(color) != 4:
                self.fail(f"expected an RGBA pixel, got {color}")
            self.assertEqual(color[3], 131)
            self.assertGreater(color[dominant], color[2] + 10)
            for i in range(1, 6):
                self.assertEqual(result.getpixel((i, 0)), pixels[i])
        self.assertEqual(original.getpixel((0, 0)), pixels[0])

    @unittest.skipUnless(os.getenv("DAIMAO_XVFB") == "1", "isolated Xvfb only")
    def test_scene_below_face_at_both_scales(self):
        from daimao import desktop
        self.assertTrue(hasattr(desktop, "mat"))
        for scale in (1, 2):
            for scene in ("meadow", "moon"):
                surface, region = desktop.mat(scene, 180, scale)
                self.assertEqual(surface.get_device_scale(), (scale, scale))
                self.assertTrue(region.contains_point(90, 167))
                self.assertGreater(region.get_extents().y, 120)
