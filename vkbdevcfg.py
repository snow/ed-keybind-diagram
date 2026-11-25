"""Read macro assignments from a diagram saved by VKBDevCfg.

In the diagram window's "Logical Level" view, a button that runs a VKB macro
is drawn as a bright green field labelled "Macro" with a small "#N" in its
bottom-right corner, and the button number in the grey box to its left.
Fields are found by colour; the numbers are read with Windows' built-in OCR
(Windows.Media.Ocr through the `winrt` packages), so this works on Windows
only.
"""
import asyncio
import re
from collections import Counter

import cv2
import numpy as np
from PIL import Image, ImageOps


def _green_fields(img):
    """Bounding boxes (x, y, w, h) of the green macro fields."""
    a = np.asarray(img).astype(int)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    green = ((g > 180) & (r < 120) & (b < 120)).astype(np.uint8)
    _, _, stats, _ = cv2.connectedComponentsWithStats(green, connectivity=4)
    # Fields are solid wide boxes; connector lines and dots are not.
    return [tuple(int(v) for v in s[:4]) for s in stats[1:]
            if s[2] >= 60 and 12 <= s[3] <= 60 and s[4] > 0.5 * s[2] * s[3]]


class _Ocr:
    def __init__(self):
        from winrt.windows.graphics.imaging import BitmapPixelFormat, SoftwareBitmap
        from winrt.windows.media.ocr import OcrEngine
        from winrt.windows.storage.streams import DataWriter
        self._fmt, self._bitmap, self._writer = BitmapPixelFormat, SoftwareBitmap, DataWriter
        self._engine = OcrEngine.try_create_from_user_profile_languages()

    async def text(self, img):
        r, g, b, a = img.convert("RGBA").split()
        w = self._writer()
        w.write_bytes(Image.merge("RGBA", (b, g, r, a)).tobytes())
        bmp = self._bitmap.create_copy_from_buffer(
            w.detach_buffer(), self._fmt.BGRA8, img.width, img.height)
        return (await self._engine.recognize_async(bmp)).text


def _variants(crop):
    """Zoomed and padded copies of a crop; OCR on small text is hit-and-miss."""
    for scale in (5, 4, 3, 6):
        for resample in (Image.BICUBIC, Image.LANCZOS):
            for mode in ("rgb", "auto"):
                img = crop if mode == "rgb" else ImageOps.autocontrast(crop.convert("L"), 2)
                img = img.resize((img.width * scale, img.height * scale), resample)
                for pad in (30, 10, 0):
                    fill = (255, 255, 255) if img.mode == "RGB" else 255
                    yield ImageOps.expand(img, border=pad * scale // 2, fill=fill)


async def _vote(ocr, crops, pattern):
    """Most frequent number matching `pattern` over many OCR attempts, or None."""
    votes = Counter()
    for crop in crops:
        for img in _variants(crop):
            for m in re.findall(pattern, await ocr.text(img)):
                votes[int(m)] += 1
            if votes and votes.most_common(1)[0][1] >= 5:
                return votes.most_common(1)[0][0]
    if not votes:
        return None
    (best, n), *rest = votes.most_common()
    return None if rest and rest[0][1] == n else best


def read_macro_buttons(path):
    """{button number: macro number or None} from a saved Logical Level diagram."""
    img = Image.open(path).convert("RGB")
    ocr = _Ocr()

    async def run():
        found = {}
        for x, y, w, h in _green_fields(img):
            # Grey box with the button number, just left of the field.
            box = [img.crop((x - left, y, x - 2, y + h)) for left in (34, 30)]
            button = await _vote(ocr, box, r"\d+")
            # "#N" sits at the field's right end.
            label = [img.crop((x + int(w * f), y, x + w, y + h)) for f in (0.6, 0.45, 0.0)]
            macro = await _vote(ocr, label, r"#\s*(\d+)")
            if button is None:
                print(f"  WARNING: cannot read the button number of the macro field at"
                      f" ({x}, {y}) in {path}")
                continue
            found[button] = macro
        return found

    return asyncio.run(run())


if __name__ == "__main__":
    import sys
    for button, macro in sorted(read_macro_buttons(sys.argv[1]).items()):
        print(f"button {button}: macro {'#' + str(macro) if macro else 'unreadable'}")
