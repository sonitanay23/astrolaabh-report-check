"""Load a report file (PDF or image) into a list of pages.

Each page has:
  page         page number (1-based)
  text         text we can quote from, or None if we still need to read it
  image        PNG bytes of the page (for the AI to look at), or None
  text_source  "pdf_text_layer" (exact text from the PDF) or "needs_transcription"
  quality      for image pages: sharpness/contrast scores and whether the scan is unclear
"""
import re
from pathlib import Path

import pymupdf

from .quality import image_quality

IMAGE_TYPES = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}
MIN_TEXT_CHARS = 40   # a PDF page with less text than this is treated as a scanned image
MAX_PAGES = 6         # lab reports are short; long brochures are cut to keep cost down
RENDER_DPI = 200


def load_pages(path):
    path = Path(path)
    ext = path.suffix.lower()
    if ext == ".pdf":
        return _load_pdf(path)
    if ext in IMAGE_TYPES:
        data = path.read_bytes()
        return [{"page": 1, "text": None, "image": data, "mime": IMAGE_TYPES[ext],
                 "text_source": "needs_transcription", "quality": image_quality(data)}]
    raise ValueError(f"Unsupported file type: {ext} (use PDF, JPG, PNG or WEBP)")


def _load_pdf(path):
    pages = []
    with pymupdf.open(path) as doc:
        for i, page in enumerate(doc):
            if i >= MAX_PAGES:
                break
            # sort=True keeps the visual reading order, so labels stay next to their values.
            # Long runs of spaces (column gaps) are shortened to 3 spaces to save tokens.
            text = re.sub(r" {4,}", "   ", page.get_text("text", sort=True)).strip()
            if len(text) >= MIN_TEXT_CHARS:
                pages.append({"page": i + 1, "text": text, "image": None, "mime": None,
                              "text_source": "pdf_text_layer"})
            else:
                png = page.get_pixmap(dpi=RENDER_DPI).tobytes("png")
                pages.append({"page": i + 1, "text": None, "image": png, "mime": "image/png",
                              "text_source": "needs_transcription", "quality": image_quality(png)})
    return pages
