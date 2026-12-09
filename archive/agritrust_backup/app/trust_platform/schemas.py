from pydantic import BaseModel, EmailStr, Field, ConfigDict
from typing import Optional
from .models import VerificationStatus

class RegisterIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    phone: Optional[str] = Field(default=None, max_length=30)
    preferred_language: str = "bn"

class LoginIn(BaseModel):
    email: EmailStr
    password: str

class ProfileIn(BaseModel):
    district: Optional[str] = None
    upazila: Optional[str] = None
    village: Optional[str] = None
    farm_size_acres: Optional[float] = Field(default=None, ge=0)
    crops: Optional[str] = None

class ProductIn(BaseModel):
    name: str = Field(min_length=2, max_length=180)
    category: str
    brand: Optional[str] = None
    manufacturer: Optional[str] = None
    registration_number: Optional[str] = None
    active_ingredients: Optional[str] = None
    usage_notes: Optional[str] = None
    expiry_guidance: Optional[str] = None

class ProductUpdate(ProductIn):
    status: VerificationStatus = VerificationStatus.unverified
    verification_notes: Optional[str] = None

class EvidenceIn(BaseModel):
    source_name: str
    source_type: str
    reference_url: Optional[str] = None
    document_reference: Optional[str] = None
    notes: str

class ReportIn(BaseModel):
    product_id: Optional[int] = None
    description: str = Field(min_length=10)
    location: Optional[str] = None
