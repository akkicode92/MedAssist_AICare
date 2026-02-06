# MedCare AI

MedCare AI MVP core service implementing PRD-aligned healthcare workflows with strict role-based access control.

## What is included
- Role model: Admin, Doctor, Pharmacy
- Admin bootstrap account (`admin@medcare.com` / `Admin@123`)
- Token-based authentication
- Patient record creation and search
- Doctor notes with transcription/audio metadata
- Prescription creation and pharmacy fulfillment updates
- Invoice creation
- Document upload with versioning
- Immutable-style audit events for all key actions
- End-to-end RBAC and workflow tests

## Run tests
```bash
python -m unittest discover -s tests -v
```

## Notes
This repository currently focuses on the core domain/service layer to keep the MVP implementation portable and dependency-light in constrained environments.
