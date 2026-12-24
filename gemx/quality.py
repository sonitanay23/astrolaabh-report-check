"""Scan quality check for photos and scanned pages (plain code, no AI).

Why: for a PDF the text comes straight from the file, so it is exact. For a photo the AI copies the
text, and on a blurry photo it can misread a digit (e.g. 26 -> 16) without saying so. The quote
check cannot catch that, because it compares the AI's answer with the AI's own copy. So we measure
the photo itself and, when it is unclear, ask for a clearer scan instead of trusting the numbers.

Measures (image scaled to 1000 px wide so photos of different sizes are comparable):
  sharpness  how crisp the strongest edges are (text strokes); 99.5th percentile of the
             horizontal brightness change between neighbouring pixels
  contrast   difference between the darkest and lightest parts (1st to 99th percentile)

Calibrated on this project's reports (Dec 2026):
  real reports    sharpness 59-154, contrast 134-255
  T4 blurry scan  sharpness 13,     contrast 41
The limits below sit between the two groups.
"""
import io

import numpy as np
from PIL import Image, ImageOps

SHARPNESS_MIN = 40
CONTRAST_MIN = 80


def image_quality(data):
    """Score image bytes. Returns None if the image can't be opened."""
    try:
        im = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("L")
    except Exception:
        return None
    w, h = im.size
    g = np.asarray(im.resize((1000, max(1, round(h * 1000 / w)))), dtype=np.float32)
    sharpness = float(np.percentile(np.abs(np.diff(g, axis=1)), 99.5))
    contrast = float(np.percentile(g, 99) - np.percentile(g, 1))
    reasons = []
    if sharpness < SHARPNESS_MIN:
        reasons.append("blurry")
    if contrast < CONTRAST_MIN:
        reasons.append("faint (low contrast)")
    return {"sharpness": round(sharpness, 1), "contrast": round(contrast, 1),
            "unclear": bool(reasons), "reasons": reasons}
