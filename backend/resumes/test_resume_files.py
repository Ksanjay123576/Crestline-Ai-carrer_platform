import io
import os
import zipfile
from xml.sax.saxutils import escape
import shutil
import tempfile

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.urls import reverse
from pypdf import PdfReader, PdfWriter
from rest_framework.test import APITestCase

from resumes.models import Resume

User = get_user_model()


def make_pdf(text):
    """Build a tiny valid PDF that contains `text` (no parentheses)."""
    stream = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode()

    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        (
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>"
        ),
        b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]

    output = bytearray(b"%PDF-1.4\n")
    offsets = []

    for number, body in enumerate(objects, start=1):
        offsets.append(len(output))
        output += f"{number} 0 obj\n".encode() + body + b"\nendobj\n"

    xref_start = len(output)
    output += f"xref\n0 {len(objects) + 1}\n".encode()
    output += b"0000000000 65535 f \n"

    for offset in offsets:
        output += f"{offset:010d} 00000 n \n".encode()

    output += (
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
        f"startxref\n{xref_start}\n%%EOF\n"
    ).encode()

    return bytes(output)


def make_blank_pdf():
    """A valid PDF with no text, like a scanned resume."""
    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    buffer = io.BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


def make_encrypted_pdf(text, user_password):
    """A text PDF encrypted with the given user password ('' = open)."""
    writer = PdfWriter()
    writer.append(PdfReader(io.BytesIO(make_pdf(text))))
    writer.encrypt(user_password, "owner-secret", algorithm="AES-256")
    buffer = io.BytesIO()
    writer.write(buffer)
    return buffer.getvalue()


WORD_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


def docx_from_body(body_xml, extra_prefix=""):
    """Build a minimal valid DOCX around the given <w:body> content."""
    document = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f"{extra_prefix}"
        f'<w:document xmlns:w="{WORD_NS}"><w:body>{body_xml}</w:body></w:document>'
    )
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(
            "[Content_Types].xml",
            '<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/'
            'package/2006/content-types"><Default Extension="xml" '
            'ContentType="application/xml"/></Types>',
        )
        archive.writestr("word/document.xml", document)
    return buffer.getvalue()


def paragraph(text):
    return f"<w:p><w:r><w:t>{escape(text)}</w:t></w:r></w:p>"


def make_docx(paragraph_text, table_text=None):
    body = paragraph(paragraph_text)

    if table_text:
        body += (
            f"<w:tbl><w:tr><w:tc>{paragraph(table_text)}</w:tc></w:tr></w:tbl>"
        )

    return docx_from_body(body)


def upload(name, content, content_type="application/octet-stream"):
    return SimpleUploadedFile(name, content, content_type=content_type)


class ResumeFileTestCase(APITestCase):

    # Subclasses at the bottom of this file repeat every test with the
    # database storage that production uses.
    use_database_storage = False

    def setUp(self):
        self.media_root = tempfile.mkdtemp()
        override = override_settings(MEDIA_ROOT=self.media_root)
        override.enable()
        self.addCleanup(override.disable)
        self.addCleanup(shutil.rmtree, self.media_root, ignore_errors=True)

        if self.use_database_storage:
            storages = override_settings(STORAGES={
                "default": {"BACKEND": "resumes.storage.DatabaseStorage"},
                "staticfiles": {
                    "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"
                },
            })
            storages.enable()
            self.addCleanup(storages.disable)

        self.alice = User.objects.create_user(
            username="alice", email="alice@example.com", password="Str0ng-Pass!42"
        )
        self.bob = User.objects.create_user(
            username="bob", email="bob@example.com", password="Str0ng-Pass!42"
        )
        self.client.force_authenticate(self.alice)

    def files_on_disk(self):
        """Every stored file (a path on disk, or a name in the database)."""
        if self.use_database_storage:
            from resumes.models import StoredFile

            return list(StoredFile.objects.values_list("name", flat=True))

        found = []
        for folder, _, names in os.walk(self.media_root):
            found.extend(os.path.join(folder, name) for name in names)
        return found

    def file_exists(self, stored):
        if self.use_database_storage:
            from resumes.models import StoredFile

            return StoredFile.objects.filter(name=stored).exists()

        return os.path.exists(stored)

    def post_resume(self, name="cv.pdf", content=None, title="My CV"):
        content = content if content is not None else make_pdf("Python Django MySQL REST")
        data = {"file": upload(name, content)}
        if title is not None:
            data["title"] = title
        return self.client.post(reverse("resume-list-create"), data, format="multipart")


class UploadTests(ResumeFileTestCase):

    def test_pdf_upload_extracts_skills_and_becomes_primary(self):
        response = self.post_resume()

        self.assertEqual(response.status_code, 201)
        self.assertIn("Python", response.data["extracted_skills"])
        self.assertTrue(response.data["is_primary"])
        self.assertEqual(response.data["file_type"], "pdf")
        self.assertEqual(response.data["original_filename"], "cv.pdf")

    def test_response_never_exposes_file_url_or_full_text(self):
        response = self.post_resume()

        self.assertNotIn("file", response.data)
        self.assertNotIn("extracted_text", response.data)

    def test_docx_upload_reads_paragraphs_and_tables(self):
        content = make_docx("Skills: Python and Django", table_text="MySQL Git")

        response = self.post_resume("resume.docx", content)

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["file_type"], "docx")
        for skill in ("Python", "MySQL"):
            self.assertIn(skill, response.data["extracted_skills"])

    def test_second_resume_is_not_primary(self):
        self.post_resume()
        response = self.post_resume("second.pdf", title="Second")

        self.assertFalse(response.data["is_primary"])

    def test_title_defaults_to_file_name(self):
        response = self.post_resume("backend_cv.pdf", title=None)

        self.assertEqual(response.data["title"], "backend_cv")

    def test_stored_name_is_random_and_in_user_folder(self):
        self.post_resume("my_secret_cv.pdf")

        stored = Resume.objects.get().file.name
        self.assertTrue(stored.startswith(f"resumes/{self.alice.id}/"))
        self.assertNotIn("my_secret_cv", stored)
        self.assertTrue(stored.endswith(".pdf"))

    def test_resume_limit_is_enforced(self):
        with override_settings(MAX_RESUMES_PER_USER=2):
            self.post_resume("a.pdf")
            self.post_resume("b.pdf")
            response = self.post_resume("c.pdf")

        self.assertEqual(response.status_code, 400)
        self.assertEqual(Resume.objects.count(), 2)


class DocxReadingTests(ResumeFileTestCase):

    def test_text_inside_text_boxes_is_read(self):
        box = (
            "<w:p><w:r><w:pict><w:txbxContent>"
            f"{paragraph('Skills: Docker and Linux')}"
            "</w:txbxContent></w:pict></w:r></w:p>"
        )

        response = self.post_resume("boxes.docx", docx_from_body(box))

        self.assertEqual(response.status_code, 201)
        self.assertIn("Docker", response.data["extracted_skills"])

    def test_docx_with_entity_declarations_is_rejected(self):
        evil = (
            '<!DOCTYPE d [<!ENTITY a "aaaaaaaaaa">]>'
        )
        content = docx_from_body(paragraph("&a;"), extra_prefix=evil)

        response = self.post_resume("evil.docx", content)

        self.assertEqual(response.status_code, 400)
        self.assertEqual(Resume.objects.count(), 0)
        self.assertEqual(self.files_on_disk(), [])

    def test_empty_docx_is_rejected_with_clear_message(self):
        response = self.post_resume("empty.docx", docx_from_body(paragraph("   ")))

        self.assertEqual(response.status_code, 400)
        self.assertIn("No readable text", response.data["file"][0])


class EncryptedPdfTests(ResumeFileTestCase):

    def test_pdf_with_only_permission_restrictions_is_accepted(self):
        content = make_encrypted_pdf("Python Django MySQL", user_password="")

        response = self.post_resume("restricted.pdf", content)

        self.assertEqual(response.status_code, 201)
        self.assertIn("Python", response.data["extracted_skills"])

    def test_pdf_that_needs_a_password_is_rejected(self):
        content = make_encrypted_pdf("Python Django", user_password="secret")

        response = self.post_resume("locked.pdf", content)

        self.assertEqual(response.status_code, 400)
        self.assertIn("password", response.data["file"][0])
        self.assertEqual(Resume.objects.count(), 0)
        self.assertEqual(self.files_on_disk(), [])


class UploadRejectionTests(ResumeFileTestCase):

    def assert_rejected(self, response):
        self.assertEqual(response.status_code, 400)
        self.assertIn("file", response.data)
        self.assertEqual(Resume.objects.count(), 0)
        self.assertEqual(self.files_on_disk(), [])

    def test_wrong_extensions_are_rejected(self):
        for name in ("cv.txt", "cv.doc", "cv.exe", "cv"):
            with self.subTest(name=name):
                self.assert_rejected(self.post_resume(name, b"%PDF-1.4 text"))

    def test_text_renamed_to_pdf_is_rejected(self):
        self.assert_rejected(self.post_resume("cv.pdf", b"just some text"))

    def test_text_renamed_to_docx_is_rejected(self):
        self.assert_rejected(self.post_resume("cv.docx", b"just some text"))

    def test_zip_without_word_document_is_rejected(self):
        buffer = io.BytesIO()
        import zipfile
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr("hello.txt", "hi")

        self.assert_rejected(self.post_resume("cv.docx", buffer.getvalue()))

    def test_empty_file_is_rejected(self):
        self.assert_rejected(self.post_resume("cv.pdf", b""))

    def test_oversized_file_is_rejected(self):
        content = b"%PDF-" + b"0" * (5 * 1024 * 1024)
        self.assert_rejected(self.post_resume("big.pdf", content))

    def test_scanned_pdf_is_rejected_and_nothing_is_stored(self):
        response = self.post_resume("scan.pdf", make_blank_pdf())

        self.assert_rejected(response)
        self.assertIn("OCR", response.data["file"][0])


class AccessControlTests(ResumeFileTestCase):

    def setUp(self):
        super().setUp()
        self.resume_id = self.post_resume().data["id"]
        self.client.force_authenticate(self.bob)

    def test_other_user_sees_nothing_in_list(self):
        response = self.client.get(reverse("resume-list-create"))

        self.assertEqual(len(response.data["results"] if "results" in response.data else response.data), 0)

    def test_other_user_cannot_view_change_delete_or_download(self):
        detail = reverse("resume-detail", args=[self.resume_id])

        self.assertEqual(self.client.get(detail).status_code, 404)
        self.assertEqual(self.client.patch(detail, {"title": "x"}, format="json").status_code, 404)
        self.assertEqual(self.client.delete(detail).status_code, 404)
        self.assertEqual(
            self.client.get(reverse("resume-download", args=[self.resume_id])).status_code, 404
        )
        self.assertEqual(
            self.client.post(reverse("set-primary-resume", args=[self.resume_id])).status_code, 404
        )

        self.assertTrue(Resume.objects.filter(pk=self.resume_id).exists())

    def test_anonymous_users_are_rejected(self):
        self.client.force_authenticate(None)

        self.assertEqual(self.client.get(reverse("resume-list-create")).status_code, 401)
        self.assertEqual(
            self.client.get(reverse("resume-download", args=[self.resume_id])).status_code, 401
        )

    def test_uploaded_file_is_not_reachable_through_media_url(self):
        from django.conf import settings
        stored = Resume.objects.get(pk=self.resume_id).file.name

        response = self.client.get(f"{settings.MEDIA_URL}{stored}")

        self.assertEqual(response.status_code, 404)


class DownloadTests(ResumeFileTestCase):

    def test_owner_downloads_original_file(self):
        content = make_pdf("Python Django")
        resume_id = self.post_resume("My CV.pdf", content).data["id"]

        response = self.client.get(reverse("resume-download", args=[resume_id]))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/pdf")
        self.assertIn("attachment", response["Content-Disposition"])
        self.assertEqual(b"".join(response.streaming_content), content)


class ReplaceAndDeleteTests(ResumeFileTestCase):

    def test_delete_removes_stored_file(self):
        resume_id = self.post_resume().data["id"]
        self.assertEqual(len(self.files_on_disk()), 1)

        response = self.client.delete(reverse("resume-detail", args=[resume_id]))

        self.assertEqual(response.status_code, 204)
        self.assertEqual(self.files_on_disk(), [])

    def test_deleting_primary_promotes_another_resume(self):
        first = self.post_resume("a.pdf", title="First").data["id"]
        second = self.post_resume("b.pdf", title="Second").data["id"]

        self.client.delete(reverse("resume-detail", args=[first]))

        self.assertTrue(Resume.objects.get(pk=second).is_primary)

    def test_set_primary_is_exclusive(self):
        first = self.post_resume("a.pdf", title="First").data["id"]
        second = self.post_resume("b.pdf", title="Second").data["id"]

        self.client.post(reverse("set-primary-resume", args=[second]))

        self.assertFalse(Resume.objects.get(pk=first).is_primary)
        self.assertTrue(Resume.objects.get(pk=second).is_primary)

    def test_replace_swaps_file_and_keeps_primary(self):
        resume_id = self.post_resume("old.pdf").data["id"]
        old_path = self.files_on_disk()[0]

        response = self.client.patch(
            reverse("resume-detail", args=[resume_id]),
            {"file": upload("new.docx", make_docx("Skills: SQL and React"))},
            format="multipart",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["file_type"], "docx")
        self.assertEqual(response.data["original_filename"], "new.docx")
        self.assertTrue(response.data["is_primary"])
        self.assertIn("SQL", response.data["extracted_skills"])
        self.assertFalse(self.file_exists(old_path))
        self.assertEqual(len(self.files_on_disk()), 1)

    def test_failed_replace_keeps_old_resume_untouched(self):
        resume_id = self.post_resume("old.pdf").data["id"]
        old_path = self.files_on_disk()[0]

        response = self.client.patch(
            reverse("resume-detail", args=[resume_id]),
            {"file": upload("scan.pdf", make_blank_pdf())},
            format="multipart",
        )

        self.assertEqual(response.status_code, 400)
        self.assertTrue(self.file_exists(old_path))
        self.assertEqual(len(self.files_on_disk()), 1)
        self.assertIn("Python", Resume.objects.get(pk=resume_id).extracted_skills)

    def test_rename_only_changes_title(self):
        resume_id = self.post_resume().data["id"]

        response = self.client.patch(
            reverse("resume-detail", args=[resume_id]),
            {"title": "Renamed"},
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["title"], "Renamed")
        self.assertEqual(len(self.files_on_disk()), 1)

    def test_put_is_not_allowed(self):
        resume_id = self.post_resume().data["id"]

        response = self.client.put(
            reverse("resume-detail", args=[resume_id]), {"title": "x"}, format="json"
        )

        self.assertEqual(response.status_code, 405)


# Repeat every flow with the database storage used in production.
for _base in (
    UploadTests,
    UploadRejectionTests,
    DocxReadingTests,
    EncryptedPdfTests,
    AccessControlTests,
    DownloadTests,
    ReplaceAndDeleteTests,
):
    _name = f"Database{_base.__name__}"
    globals()[_name] = type(_name, (_base,), {"use_database_storage": True})

del _base, _name
