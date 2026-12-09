# Database schema

- users(id, full_name, email unique, phone, password_hash, role, preferred_language, is_active, created_at)
- farmer_profiles(id, user_id unique FK users, district, upazila, village, farm_size_acres, crops)
- products(id, name, category, brand, manufacturer, registration_number, active_ingredients, usage_notes, expiry_guidance, status, verification_notes, created_by, created_at)
- evidence(id, product_id FK products, source_name, source_type, reference_url, document_reference, notes, reviewed, created_by, created_at)
- reports(id, user_id FK users, product_id nullable FK products, description, location, status, created_at)

Product has many Evidence records. User has one optional FarmerProfile. User has many Reports.
