"""Seed the AgriTrust source catalogue:  python -m app.agritrust.seed_sources"""
from .database import SessionLocal, init_db
from .models import DataSource

SOURCES = [
 {"name":"DAE PRISM pesticide list","authority":"Department of Agricultural Extension (DAE)","category":"pesticide","source_type":"official_public_database","url":"https://prism.dae.gov.bd/pesticide-list","access_method":"manual_or_authorized_export","refresh_frequency":"monthly","notes":"Publicly accessible district/upazila pesticide listing. Confirm current record and scope before treating any result as definitive."},
 {"name":"DAE registered agricultural pesticides list","authority":"Department of Agricultural Extension (DAE)","category":"pesticide","source_type":"official_public_document","url":"https://dae.gov.bd/","access_method":"manual_document_review","refresh_frequency":"quarterly","notes":"DAE website publishes registered agricultural pesticide lists. Store the exact PDF URL and publication date when importing a specific edition."},
 {"name":"Seed variety release and registration information","authority":"National Seed Board / Ministry of Agriculture","category":"seed","source_type":"official_public_information","url":"https://moa.gov.bd/","access_method":"manual_document_review","refresh_frequency":"quarterly","notes":"Use the relevant official NSB/Seed Wing release or registration records. Do not infer variety registration from variety descriptions."},
 {"name":"Fertilizer registration and regulatory information","authority":"Department of Agricultural Extension (DAE)","category":"fertilizer","source_type":"official_public_information","url":"https://dae.gov.bd/","access_method":"manual_document_review","refresh_frequency":"quarterly","notes":"Locate the exact current official register/document before importing. A legal rule or application procedure is not itself a product registration record."}
]

init_db()
db=SessionLocal()
try:
 for item in SOURCES:
  if not db.query(DataSource).filter_by(name=item["name"]).first():
   db.add(DataSource(**item,status="active"))
 db.commit()
 print("AgriTrust source catalogue seeded.")
finally:
 db.close()
