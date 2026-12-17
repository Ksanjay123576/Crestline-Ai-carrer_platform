import io
import zipfile
from xml.etree import ElementTree

from pypdf import PdfReader

from .ocr import extract_pdf_text_with_ocr

MAX_PDF_PAGES = 10
MAX_TEXT_CHARS = 100_000
MAX_DOCX_XML_BYTES = 20 * 1024 * 1024

WORD_NS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"

NO_TEXT_MESSAGE = (
    "No readable text was found in this file. If it is a scanned or "
    "image-only document, upload a text-based PDF or a DOCX file."
)


def extract_text_from_pdf(file):
    try:
        reader = PdfReader(file)

        # Many exported PDFs are "encrypted" only to restrict printing or
        # copying and open with an empty password. Only reject PDFs that
        # really need a password to open.
        if reader.is_encrypted and reader.decrypt("") == 0:
            raise ValueError(
                "This PDF is password-protected. Remove the password "
                "and upload it again."
            )

        chunks = []

        # Resumes are short; reading only the first pages also limits
        # the work a malicious or huge PDF can cause.
        for page in reader.pages[:MAX_PDF_PAGES]:
            page_text = page.extract_text()

            if page_text:
                chunks.append(page_text)

    except ValueError:
        raise

    except Exception:
        raise ValueError(
            "This PDF could not be read. It may be corrupted."
        ) from None

    return "\n".join(chunks)


def extract_text_from_docx(file):
    """
    Read a DOCX with the standard library only (a DOCX is a zip file whose
    text lives in word/document.xml). This avoids compiled dependencies,
    reads tables and text boxes in document order, and never needs a DTD.
    """
    try:
        with zipfile.ZipFile(file) as archive:
            with archive.open("word/document.xml") as part:
                xml_bytes = part.read(MAX_DOCX_XML_BYTES + 1)

        if len(xml_bytes) > MAX_DOCX_XML_BYTES:
            raise ValueError("document.xml is too large")

        # Real Word files never contain a DTD or entity declarations.
        # Refusing them blocks XML entity-expansion attacks.
        if b"<!DOCTYPE" in xml_bytes or b"<!ENTITY" in xml_bytes:
            raise ValueError("unexpected DTD")

        lines = []
        current = []

        for _, element in ElementTree.iterparse(
            io.BytesIO(xml_bytes), events=("end",)
        ):
            tag = element.tag

            if tag == f"{WORD_NS}t":
                current.append(element.text or "")
            elif tag == f"{WORD_NS}tab":
                current.append("\t")
            elif tag in (f"{WORD_NS}br", f"{WORD_NS}cr"):
                current.append("\n")
            elif tag == f"{WORD_NS}p":
                lines.append("".join(current))
                current = []

        lines.append("".join(current))

    except Exception:
        raise ValueError(
            "This DOCX file could not be read. It may be corrupted."
        ) from None

    return "\n".join(lines)


def extract_resume(file, extension):
    """
    Return (text, used_ocr) for an uploaded resume, or raise ValueError
    with a message that is safe to show to the user.

    Text-based PDFs and DOCX files are read locally. When a PDF has no
    text layer (a scan or image-only file), the configured OCR provider
    is tried before giving up.
    """
    extension = extension.lower()

    if extension == ".pdf":
        text = extract_text_from_pdf(file).strip()
        used_ocr = False

        if not text:
            # read() starts from the beginning, which is also what the
            # PDF reader needed, so reset the position first.
            file.seek(0)
            pdf_bytes = file.read()
            file.seek(0)

            text = extract_pdf_text_with_ocr(pdf_bytes).strip()
            used_ocr = True
    elif extension == ".docx":
        text = extract_text_from_docx(file).strip()
        used_ocr = False
    else:
        raise ValueError("Only PDF and DOCX files are allowed.")

    file.seek(0)

    text = text[:MAX_TEXT_CHARS]

    if not text:
        raise ValueError(NO_TEXT_MESSAGE)

    return text, used_ocr


def extract_resume_text(file, extension):
    """Return just the resume text (kept for callers that need only text)."""
    text, _used_ocr = extract_resume(file, extension)
    return text
