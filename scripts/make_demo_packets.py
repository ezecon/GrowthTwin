"""Generate three synthetic packet photos for demoing / smoke-testing the scan flow (no real packets needed).

    python scripts/make_demo_packets.py [out_dir]

verified.png (matches DEMO-AP-1001), expired.png (matches DEMO-AP-1002 but printed expiry is in the past),
unknown.png (a number that is not in the database). These are synthetic images, not real products.
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

FONT_CANDIDATES = ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
                   "C:/Windows/Fonts/arialbd.ttf"]


def font(size):
    for p in FONT_CANDIDATES:
        try:
            return ImageFont.truetype(p, size)
        except OSError:
            continue
    return ImageFont.load_default()


def packet(path: Path, brand, maker, reg, batch, mfg, exp):
    im = Image.new("RGB", (1200, 800), (236, 244, 230)); d = ImageDraw.Draw(im)
    d.rectangle([20, 20, 1180, 780], outline=(20, 90, 40), width=8)
    d.rectangle([20, 20, 1180, 170], fill=(24, 110, 56))
    d.text((60, 55), brand, font=font(72), fill="white")
    y = 230
    for line in (f"Manufacturer: {maker}", f"Reg. No: {reg}", f"Batch No: {batch}", f"Mfg: {mfg}", f"EXP: {exp}"):
        d.text((70, y), line, font=font(54), fill=(15, 30, 15)); y += 100
    im.save(path)


if __name__ == "__main__":
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "demo_packets"); out.mkdir(parents=True, exist_ok=True)
    packet(out / "verified.png", "NeemGuard", "Demo AgroChem Ltd", "DEMO-AP-1001", "NG2407", "07/2026", "07/2028")
    packet(out / "expired.png", "RiceShield", "Demo Crop Care", "DEMO-AP-1002", "RS2201", "03/2023", "03/2025")
    packet(out / "unknown.png", "FastGrow Plus", "Unknown Traders", "DEMO-AP-9999", "FG0001", "05/2026", "05/2028")
    print("wrote", *sorted(p.name for p in out.glob("*.png")), "to", out)
