from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum


class Role(str, Enum):
    ADMIN = "admin"
    DOCTOR = "doctor"
    PHARMACY = "pharmacy"


class PrescriptionStatus(str, Enum):
    PENDING = "pending"
    FULFILLED = "fulfilled"


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class User:
    id: int
    email: str
    password_hash: str
    role: Role
    active: bool = True


@dataclass
class Patient:
    id: int
    patient_id: str
    full_name: str
    phone: str
    created_at: datetime = field(default_factory=now_utc)


@dataclass
class DoctorNote:
    id: int
    patient_id: int
    doctor_id: int
    note_text: str
    transcription_text: str | None = None
    audio_path: str | None = None
    created_at: datetime = field(default_factory=now_utc)


@dataclass
class Prescription:
    id: int
    patient_id: int
    doctor_id: int
    medication: str
    dosage: str
    status: PrescriptionStatus = PrescriptionStatus.PENDING
    created_at: datetime = field(default_factory=now_utc)


@dataclass
class Invoice:
    id: int
    patient_id: int
    amount_cents: int
    description: str
    created_at: datetime = field(default_factory=now_utc)


@dataclass
class Document:
    id: int
    patient_id: int
    filename: str
    version: int
    content_type: str
    storage_path: str
    uploaded_at: datetime = field(default_factory=now_utc)


@dataclass
class AuditEvent:
    id: int
    actor_id: int | None
    action: str
    resource: str
    created_at: datetime = field(default_factory=now_utc)
