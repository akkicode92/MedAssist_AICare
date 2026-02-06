import unittest

from medcare import AuthError, MedCareService, PermissionError, PrescriptionStatus, Role


class MedCareTests(unittest.TestCase):
    def setUp(self):
        self.service = MedCareService()
        self.admin_token = self.service.login("admin@medcare.com", "Admin@123")
        self.admin = self.service.current_user(self.admin_token)

    def test_mvp_workflow_with_rbac(self):
        doctor = self.service.create_user(self.admin, "doc@medcare.com", "Doctor@123", Role.DOCTOR)
        pharmacy = self.service.create_user(self.admin, "pharm@medcare.com", "Pharm@123", Role.PHARMACY)

        patient = self.service.create_patient(doctor, "P-1", "Ava Stone", "9991112222")
        search_results = self.service.search_patients(doctor, "Ava")
        self.assertEqual(len(search_results), 1)

        note = self.service.add_doctor_note(
            doctor,
            patient.id,
            "Patient has mild fever.",
            transcription_text="Patient has mild fever.",
            audio_path="s3://notes/p1.wav",
        )
        self.assertEqual(note.patient_id, patient.id)

        rx = self.service.create_prescription(doctor, patient.id, "Paracetamol", "500mg")
        with self.assertRaises(PermissionError):
            self.service.update_prescription_status(doctor, rx.id, PrescriptionStatus.FULFILLED)

        fulfilled = self.service.update_prescription_status(pharmacy, rx.id, PrescriptionStatus.FULFILLED)
        self.assertEqual(fulfilled.status, PrescriptionStatus.FULFILLED)

        invoice = self.service.create_invoice(self.admin, patient.id, 150000, "Consultation + meds")
        self.assertEqual(invoice.patient_id, patient.id)

        document = self.service.upload_document(
            doctor, patient.id, "blood_report.pdf", "application/pdf", "s3://docs/p1-v1.pdf"
        )
        self.assertEqual(document.version, 1)

        timeline = self.service.patient_timeline(self.admin, patient.id)
        self.assertEqual(len(timeline["notes"]), 1)
        self.assertEqual(len(timeline["prescriptions"]), 1)
        self.assertEqual(len(timeline["invoices"]), 1)
        self.assertEqual(len(timeline["documents"]), 1)

    def test_invalid_token_is_rejected(self):
        with self.assertRaises(AuthError):
            self.service.current_user("invalid-token")


if __name__ == "__main__":
    unittest.main()
