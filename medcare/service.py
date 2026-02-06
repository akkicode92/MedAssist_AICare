import base64
import hashlib
import hmac
import json
from collections import defaultdict
from dataclasses import asdict
from datetime import datetime, timedelta, timezone

from .models import (
    AuditEvent,
    DoctorNote,
    Document,
    Invoice,
    Patient,
    Prescription,
    PrescriptionStatus,
    Role,
    User,
)


class AuthError(Exception):
    pass


class PermissionError(Exception):
    pass


class NotFoundError(Exception):
    pass


class ValidationError(Exception):
    pass


class MedCareService:
    def __init__(self, secret: str = "medcare-dev-secret"):
        self.secret = secret.encode("utf-8")
        self._seq = defaultdict(int)
        self.users: dict[int, User] = {}
        self.patients: dict[int, Patient] = {}
        self.notes: dict[int, DoctorNote] = {}
        self.prescriptions: dict[int, Prescription] = {}
        self.invoices: dict[int, Invoice] = {}
        self.documents: dict[int, Document] = {}
        self.audit: dict[int, AuditEvent] = {}
        self._bootstrap_admin()

    def _next(self, entity: str) -> int:
        self._seq[entity] += 1
        return self._seq[entity]

    def _hash(self, password: str) -> str:
        return hashlib.sha256(password.encode("utf-8")).hexdigest()

    def _require(self, actor: User, *roles: Role) -> None:
        if actor.role not in roles:
            raise PermissionError("forbidden")

    def _audit(self, actor_id: int | None, action: str, resource: str) -> None:
        event = AuditEvent(id=self._next("audit"), actor_id=actor_id, action=action, resource=resource)
        self.audit[event.id] = event

    def _bootstrap_admin(self):
        admin = User(
            id=self._next("users"),
            email="admin@medcare.com",
            password_hash=self._hash("Admin@123"),
            role=Role.ADMIN,
            active=True,
        )
        self.users[admin.id] = admin

    def _encode_token(self, payload: dict) -> str:
        raw = json.dumps(payload, sort_keys=True).encode("utf-8")
        sig = hmac.new(self.secret, raw, hashlib.sha256).digest()
        raw_b64 = base64.urlsafe_b64encode(raw).decode("utf-8")
        sig_b64 = base64.urlsafe_b64encode(sig).decode("utf-8")
        return f"{raw_b64}.{sig_b64}"

    def _decode_token(self, token: str) -> dict:
        try:
            raw_b64, sig_b64 = token.split(".", 1)
            raw = base64.urlsafe_b64decode(raw_b64.encode("utf-8"))
            sig = base64.urlsafe_b64decode(sig_b64.encode("utf-8"))
            expect = hmac.new(self.secret, raw, hashlib.sha256).digest()
            if not hmac.compare_digest(sig, expect):
                raise AuthError("invalid token signature")
            payload = json.loads(raw.decode("utf-8"))
            exp = datetime.fromisoformat(payload["exp"])
            if exp < datetime.now(timezone.utc):
                raise AuthError("token expired")
            return payload
        except Exception as exc:
            raise AuthError("invalid token") from exc

    def login(self, email: str, password: str) -> str:
        user = next((u for u in self.users.values() if u.email == email and u.active), None)
        if user is None or user.password_hash != self._hash(password):
            raise AuthError("invalid credentials")
        payload = {"sub": user.id, "exp": (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()}
        token = self._encode_token(payload)
        self._audit(user.id, "login", f"user:{user.id}")
        return token

    def current_user(self, token: str) -> User:
        payload = self._decode_token(token)
        user = self.users.get(payload["sub"])
        if user is None or not user.active:
            raise AuthError("user not found")
        return user

    def create_user(self, actor: User, email: str, password: str, role: Role) -> User:
        self._require(actor, Role.ADMIN)
        if any(u.email == email for u in self.users.values()):
            raise ValidationError("user already exists")
        user = User(id=self._next("users"), email=email, password_hash=self._hash(password), role=role)
        self.users[user.id] = user
        self._audit(actor.id, "create_user", f"user:{user.id}")
        return user

    def create_patient(self, actor: User, patient_id: str, full_name: str, phone: str) -> Patient:
        self._require(actor, Role.ADMIN, Role.DOCTOR)
        if any(p.patient_id == patient_id for p in self.patients.values()):
            raise ValidationError("patient id already exists")
        patient = Patient(id=self._next("patients"), patient_id=patient_id, full_name=full_name, phone=phone)
        self.patients[patient.id] = patient
        self._audit(actor.id, "create_patient", f"patient:{patient.id}")
        return patient

    def search_patients(self, actor: User, query: str) -> list[Patient]:
        self._require(actor, Role.ADMIN, Role.DOCTOR)
        q = query.lower()
        matches = [
            p
            for p in self.patients.values()
            if q in p.full_name.lower() or q in p.patient_id.lower() or q in p.phone.lower()
        ]
        self._audit(actor.id, "search_patients", f"query:{query}")
        return sorted(matches, key=lambda p: p.created_at, reverse=True)

    def add_doctor_note(
        self,
        actor: User,
        patient_id: int,
        note_text: str,
        transcription_text: str | None = None,
        audio_path: str | None = None,
    ) -> DoctorNote:
        self._require(actor, Role.DOCTOR)
        if patient_id not in self.patients:
            raise NotFoundError("patient not found")
        note = DoctorNote(
            id=self._next("notes"),
            patient_id=patient_id,
            doctor_id=actor.id,
            note_text=note_text,
            transcription_text=transcription_text,
            audio_path=audio_path,
        )
        self.notes[note.id] = note
        self._audit(actor.id, "add_note", f"patient:{patient_id}")
        return note

    def create_prescription(self, actor: User, patient_id: int, medication: str, dosage: str) -> Prescription:
        self._require(actor, Role.DOCTOR)
        if patient_id not in self.patients:
            raise NotFoundError("patient not found")
        prescription = Prescription(
            id=self._next("prescriptions"),
            patient_id=patient_id,
            doctor_id=actor.id,
            medication=medication,
            dosage=dosage,
        )
        self.prescriptions[prescription.id] = prescription
        self._audit(actor.id, "create_prescription", f"prescription:{prescription.id}")
        return prescription

    def update_prescription_status(self, actor: User, prescription_id: int, status: PrescriptionStatus) -> Prescription:
        self._require(actor, Role.PHARMACY)
        prescription = self.prescriptions.get(prescription_id)
        if prescription is None:
            raise NotFoundError("prescription not found")
        prescription.status = status
        self._audit(actor.id, "update_prescription", f"prescription:{prescription.id}")
        return prescription

    def create_invoice(self, actor: User, patient_id: int, amount_cents: int, description: str) -> Invoice:
        self._require(actor, Role.ADMIN)
        if patient_id not in self.patients:
            raise NotFoundError("patient not found")
        invoice = Invoice(
            id=self._next("invoices"), patient_id=patient_id, amount_cents=amount_cents, description=description
        )
        self.invoices[invoice.id] = invoice
        self._audit(actor.id, "create_invoice", f"invoice:{invoice.id}")
        return invoice

    def upload_document(
        self, actor: User, patient_id: int, filename: str, content_type: str, storage_path: str
    ) -> Document:
        self._require(actor, Role.ADMIN, Role.DOCTOR)
        if patient_id not in self.patients:
            raise NotFoundError("patient not found")
        versions = [d.version for d in self.documents.values() if d.patient_id == patient_id and d.filename == filename]
        version = (max(versions) + 1) if versions else 1
        doc = Document(
            id=self._next("documents"),
            patient_id=patient_id,
            filename=filename,
            version=version,
            content_type=content_type,
            storage_path=storage_path,
        )
        self.documents[doc.id] = doc
        self._audit(actor.id, "upload_document", f"document:{doc.id}")
        return doc

    def patient_timeline(self, actor: User, patient_id: int) -> dict:
        self._require(actor, Role.ADMIN, Role.DOCTOR, Role.PHARMACY)
        patient = self.patients.get(patient_id)
        if patient is None:
            raise NotFoundError("patient not found")
        self._audit(actor.id, "view_timeline", f"patient:{patient_id}")
        return {
            "patient": asdict(patient),
            "notes": [asdict(n) for n in self.notes.values() if n.patient_id == patient_id],
            "prescriptions": [asdict(p) for p in self.prescriptions.values() if p.patient_id == patient_id],
            "invoices": [asdict(i) for i in self.invoices.values() if i.patient_id == patient_id],
            "documents": [asdict(d) for d in self.documents.values() if d.patient_id == patient_id],
        }

    def get_audit_logs(self, actor: User) -> list[AuditEvent]:
        self._require(actor, Role.ADMIN)
        return sorted(self.audit.values(), key=lambda e: e.created_at, reverse=True)
