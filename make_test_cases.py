"""Create SYNTHETIC test reports for the required edge cases.

They come from a made-up laboratory ("Sample Gem Testing Lab") and every page carries a
'SYNTHETIC TEST DOCUMENT' watermark. Real lab reports are never edited or copied.

Creates in reports/test_cases/:
  T1_neelam_no_origin.pdf   natural blue sapphire, NO origin and NO treatment statement
  T2a_ruby_first.png        a ruby report, 10.90 ct, no indications of heating
  T2b_ruby_second.pdf       a "second report" for the same stone: 10.70 ct, indications of heating
  T4_blurry_scan.jpg        T2a photographed badly: tilted, blurred, low contrast, heavy compression
"""
from pathlib import Path

import pymupdf
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

OUT = Path(__file__).parent / "reports" / "test_cases"
WATERMARK = "SYNTHETIC TEST DOCUMENT - NOT A REAL LAB REPORT"

T1 = [("Report No", "STL-26-1001"), ("Date", "02 December 2026"),
      ("Object", "One loose stone"), ("Weight", "5.21 ct"),
      ("Shape and cut", "Oval, mixed cut"), ("Colour", "Blue"),
      ("Identification", "Natural Sapphire"), ("Species", "Natural Corundum"),
      ("Comments", "The stone examined is a natural corundum of blue colour.")]
T2A = [("Report No", "STL-26-2001"), ("Date", "05 December 2026"),
       ("Object", "One loose stone"), ("Weight", "10.90 ct"),
       ("Shape and cut", "Cushion, mixed cut"), ("Colour", "Red"),
       ("Identification", "Natural Ruby"), ("Species", "Natural Corundum"),
       ("Treatment", "No indications of heating"), ("Origin", "Burma (Myanmar)")]
T2B = [("Report No", "SOL-77-0042"), ("Date", "18 December 2026"),
       ("Object", "One loose stone"), ("Weight", "10.70 ct"),
       ("Shape and cut", "Cushion, mixed cut"), ("Colour", "Red"),
       ("Identification", "Natural Ruby"), ("Species", "Natural Corundum"),
       ("Treatment", "Indications of heating"), ("Origin", "Burma (Myanmar)")]


def font(size, bold=False):
    for name in (["DejaVuSans-Bold.ttf", "Arial Bold.ttf"] if bold else ["DejaVuSans.ttf", "Arial.ttf"]):
        for folder in ("/usr/share/fonts/truetype/dejavu/", "/Library/Fonts/", "/System/Library/Fonts/Supplemental/", ""):
            try:
                return ImageFont.truetype(folder + name, size)
            except OSError:
                continue
    return ImageFont.load_default()


def make_png(rows, lab, path):
    img = Image.new("RGB", (1400, 1000), "white")
    d = ImageDraw.Draw(img)
    d.rectangle([30, 30, 1370, 970], outline=(60, 60, 60), width=3)
    d.text((70, 70), lab, font=font(44, True), fill=(20, 20, 20))
    d.text((70, 130), "Gemstone Identification Report", font=font(28), fill=(80, 80, 80))
    y = 210
    for k, v in rows:
        d.text((70, y), k, font=font(28), fill=(110, 110, 110))
        d.text((420, y), v, font=font(28, True), fill=(20, 20, 20))
        y += 62
    d.text((70, 900), WATERMARK, font=font(24, True), fill=(200, 40, 40))
    img.save(path)
    return img


def make_pdf(rows, lab, path):
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((50, 70), lab, fontsize=20, fontname="hebo")
    page.insert_text((50, 95), "Gemstone Identification Report", fontsize=12)
    y = 140
    for k, v in rows:
        page.insert_text((50, y), f"{k}:", fontsize=11, color=(0.4, 0.4, 0.4))
        page.insert_text((200, y), v, fontsize=11, fontname="hebo")
        y += 26
    page.insert_text((50, 800), WATERMARK, fontsize=10, color=(0.8, 0.1, 0.1), fontname="hebo")
    doc.save(path)


def make_blurry(img, path):
    bad = img.rotate(4, expand=True, fillcolor="white").resize((760, 560))
    bad = bad.filter(ImageFilter.GaussianBlur(1.5))
    bad = ImageEnhance.Contrast(bad).enhance(0.5)
    bad = ImageEnhance.Brightness(bad).enhance(1.15)
    bad.save(path, quality=12)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    make_pdf(T1, "Sample Gem Testing Lab", OUT / "T1_neelam_no_origin.pdf")
    first = make_png(T2A, "Sample Gem Testing Lab", OUT / "T2a_ruby_first.png")
    make_pdf(T2B, "Second Opinion Gem Lab", OUT / "T2b_ruby_second.pdf")
    make_blurry(first, OUT / "T4_blurry_scan.jpg")
    print("Created:", *sorted(p.name for p in OUT.iterdir()), sep="\n  ")
