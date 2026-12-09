"""Seed clearly-labelled DEMO products so the scan flow can be shown without official data.

    python -m app.agritrust.seed_demo            # add demo rows
    python -m app.agritrust.seed_demo --remove   # delete them

Every row has is_demo=True and a DEMO- registration number. They are NOT official register entries. Use
`/admin/data/import-csv` with a real DAE/NSB export for production data (see docs/agritrust/DATA_GUIDE.md).
"""
import sys

from .database import SessionLocal, init_db
from .models import Product, VerificationStatus

DEMO = [
    ("DEMO-AP-1001", "Demo Neem Guard", "pesticide", "NeemGuard", "Demo AgroChem Ltd", "Azadirachtin 0.15%", VerificationStatus.verified),
    ("DEMO-AP-1002", "Demo Rice Shield", "pesticide", "RiceShield", "Demo Crop Care", "Chlorantraniliprole 0.4% GR", VerificationStatus.verified),
    ("DEMO-AP-1003", "Demo Leaf Fungicide", "pesticide", "LeafSafe", "Demo AgroChem Ltd", "Propiconazole 25% EC", VerificationStatus.unverified),
    ("DEMO-FT-2001", "Demo NPK Mix 10-26-26", "fertilizer", "GreenMix", "Demo Fertilizer Co", "N10 P26 K26", VerificationStatus.verified),
    ("DEMO-SD-3001", "Demo Hybrid Rice Seed", "seed", "SonaliDhan Demo", "Demo Seed Company", None, VerificationStatus.verified),
]


def run(remove: bool = False) -> None:
    init_db()
    db = SessionLocal()
    try:
        if remove:
            n = db.query(Product).filter(Product.is_demo.is_(True)).delete(synchronize_session=False)
            db.commit(); print(f"Removed {n} demo products."); return
        added = 0
        for reg, name, cat, brand, maker, ing, status in DEMO:
            if db.query(Product).filter_by(registration_number=reg).first():
                continue
            db.add(Product(name=name, category=cat, brand=brand, manufacturer=maker, registration_number=reg,
                           active_ingredients=ing, status=status, is_demo=True,
                           verification_notes="DEMO DATA. Not an official register entry."))
            added += 1
        db.commit(); print(f"Added {added} demo products (is_demo=True).")
    finally:
        db.close()


if __name__ == "__main__":
    run("--remove" in sys.argv)
