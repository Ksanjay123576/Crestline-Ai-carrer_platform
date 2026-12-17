from unittest.mock import patch

from django.test import SimpleTestCase, override_settings
from django.urls import reverse

from resumes.models import Resume
from resumes.ocr import (
    GeminiPdfOcr,
    ResumeOcrError,
    extract_pdf_text_with_ocr,
)
from resumes.test_resume_files import (
    ResumeFileTestCase,
    make_blank_pdf,
    make_pdf,
    upload,
)


class ScannedPdfUploadTests(ResumeFileTestCase):

    @override_settings(RESUME_OCR_PROVIDER="gemini", GEMINI_API_KEY="test-key")
    @patch("resumes.services.extract_pdf_text_with_ocr")
    def test_scanned_pdf_is_read_with_ocr(self, ocr_mock):
        ocr_mock.return_value = (
            "Ravi Kumar\nSkills: Python, Django, MySQL\n"
            "Projects: Job portal"
        )

        response = self.post_resume(
            "scan.pdf", make_blank_pdf(), title="Scanned CV"
        )

        self.assertEqual(response.status_code, 201)
        self.assertTrue(response.data["used_ocr"])
        for skill in ("Python", "Django", "MySQL"):
            self.assertIn(skill, response.data["extracted_skills"])

        resume = Resume.objects.get(pk=response.data["id"])
        self.assertEqual(resume.extracted_text, ocr_mock.return_value.strip())
        self.assertTrue(resume.used_ocr)

        ocr_mock.assert_called_once()
        sent_bytes = ocr_mock.call_args.args[0]
        self.assertTrue(sent_bytes.startswith(b"%PDF-"))

    @override_settings(RESUME_OCR_PROVIDER="gemini", GEMINI_API_KEY="test-key")
    @patch("resumes.services.extract_pdf_text_with_ocr")
    def test_text_pdf_does_not_call_ocr(self, ocr_mock):
        response = self.post_resume()

        self.assertEqual(response.status_code, 201)
        self.assertFalse(response.data["used_ocr"])
        ocr_mock.assert_not_called()

    @override_settings(RESUME_OCR_PROVIDER="gemini", GEMINI_API_KEY="test-key")
    @patch(
        "resumes.services.extract_pdf_text_with_ocr",
        side_effect=ResumeOcrError(
            "OCR could not read this scanned PDF. Try a clearer scan."
        ),
    )
    def test_ocr_failure_rejects_upload_and_stores_nothing(self, _ocr_mock):
        response = self.post_resume("scan.pdf", make_blank_pdf())

        self.assertEqual(response.status_code, 400)
        self.assertIn("OCR", response.data["file"][0])
        self.assertEqual(Resume.objects.count(), 0)
        self.assertEqual(self.files_on_disk(), [])

    @override_settings(RESUME_OCR_PROVIDER="off")
    def test_scanned_pdf_with_ocr_off_is_rejected(self):
        response = self.post_resume("scan.pdf", make_blank_pdf())

        self.assertEqual(response.status_code, 400)
        self.assertIn("OCR", response.data["file"][0])
        self.assertEqual(Resume.objects.count(), 0)
        self.assertEqual(self.files_on_disk(), [])

    @override_settings(RESUME_OCR_PROVIDER="gemini", GEMINI_API_KEY="test-key")
    @patch(
        "resumes.services.extract_pdf_text_with_ocr",
        return_value="Skills: Python, Django, SQL",
    )
    def test_replacing_with_scanned_pdf_uses_ocr(self, _ocr_mock):
        resume_id = self.post_resume().data["id"]

        response = self.client.patch(
            reverse("resume-detail", args=[resume_id]),
            {"file": upload("scan.pdf", make_blank_pdf())},
            format="multipart",
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["used_ocr"])
        self.assertIn("Django", response.data["extracted_skills"])

    @override_settings(RESUME_OCR_PROVIDER="gemini", GEMINI_API_KEY="test-key")
    @patch(
        "resumes.services.extract_pdf_text_with_ocr",
        return_value="Skills: Python, Django",
    )
    @patch("resumes.services.extract_text_from_pdf", return_value="")
    def test_replaced_scanned_pdf_keeps_new_extracted_text(
        self, _pdf_mock, _ocr_mock
    ):
        resume_id = self.post_resume().data["id"]

        response = self.client.patch(
            reverse("resume-detail", args=[resume_id]),
            {"file": upload("scan.pdf", make_blank_pdf())},
            format="multipart",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            Resume.objects.get(pk=resume_id).extracted_text,
            "Skills: Python, Django",
        )


class OcrProviderTests(SimpleTestCase):

    @override_settings(RESUME_OCR_PROVIDER="off")
    def test_off_provider_refuses_with_clear_ocr_message(self):
        with self.assertRaises(ResumeOcrError) as caught:
            extract_pdf_text_with_ocr(make_blank_pdf())

        self.assertIn("OCR", str(caught.exception))

    @override_settings(RESUME_OCR_PROVIDER="unknown")
    def test_unknown_provider_is_rejected(self):
        with self.assertRaises(ResumeOcrError) as caught:
            extract_pdf_text_with_ocr(make_blank_pdf())

        self.assertIn("OCR", str(caught.exception))

    @override_settings(RESUME_OCR_PROVIDER="gemini", GEMINI_API_KEY="")
    def test_gemini_without_api_key_gives_safe_message(self):
        with self.assertRaises(ResumeOcrError) as caught:
            extract_pdf_text_with_ocr(make_blank_pdf())

        message = str(caught.exception)
        self.assertIn("OCR", message)
        self.assertNotIn("test-key", message)

    @override_settings(
        RESUME_OCR_PROVIDER="gemini",
        GEMINI_API_KEY="test-key",
        GEMINI_MODEL="gemini-test",
    )
    @patch("google.genai.Client")
    def test_gemini_ocr_returns_extracted_text(self, client_class):
        client = client_class.return_value
        client.models.generate_content.return_value.text = (
            "  Python Django SQL  "
        )

        text = extract_pdf_text_with_ocr(make_pdf("ignored"))

        self.assertEqual(text, "Python Django SQL")
        client_class.assert_called_once()
        call = client.models.generate_content.call_args
        self.assertEqual(call.kwargs["model"], "gemini-test")

    @override_settings(
        RESUME_OCR_PROVIDER="gemini",
        GEMINI_API_KEY="test-key",
        GEMINI_MODEL="gemini-test",
    )
    @patch("google.genai.Client")
    def test_gemini_empty_ocr_response_is_rejected(self, client_class):
        client_class.return_value.models.generate_content.return_value.text = (
            "   "
        )

        with self.assertRaises(ResumeOcrError) as caught:
            extract_pdf_text_with_ocr(make_pdf("ignored"))

        self.assertIn("OCR", str(caught.exception))

    @override_settings(
        RESUME_OCR_PROVIDER="gemini",
        GEMINI_API_KEY="test-key",
        GEMINI_MODEL="gemini-test",
    )
    @patch("google.genai.Client")
    def test_gemini_ocr_error_is_wrapped_without_leaking_details(
        self, client_class
    ):
        client_class.return_value.models.generate_content.side_effect = (
            RuntimeError("upstream secret-ish detail")
        )

        with self.assertRaises(ResumeOcrError) as caught:
            extract_pdf_text_with_ocr(make_pdf("ignored"))

        message = str(caught.exception)
        self.assertIn("OCR", message)
        self.assertNotIn("secret-ish", message)

    @override_settings(RESUME_OCR_PROVIDER="gemini", GEMINI_API_KEY="")
    def test_provider_class_requires_api_key(self):
        with self.assertRaises(ResumeOcrError):
            GeminiPdfOcr()
