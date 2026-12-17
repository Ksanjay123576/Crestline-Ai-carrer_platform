"""
OCR for scanned (image-only) resume PDFs.

Text-based PDFs and DOCX files are read locally. When a PDF has no text
layer, it can be sent to Gemini's document understanding if OCR is enabled:

    RESUME_OCR_PROVIDER=gemini
    GEMINI_API_KEY=...
    GEMINI_MODEL=...

With OCR turned off, scanned PDFs are refused with a clear message and
nothing is stored.
"""

import logging

from django.conf import settings
from google.genai import types

logger = logging.getLogger(__name__)

MAX_OCR_TEXT_CHARS = 100_000

OCR_DISABLED_MESSAGE = (
    "This PDF appears to be scanned or image-only, so its text needs OCR. "
    "OCR is not enabled on this server. Upload a text-based PDF or DOCX "
    "file, or ask the site owner to enable OCR."
)

OCR_EMPTY_MESSAGE = (
    "OCR could not find any readable text in this scanned PDF. "
    "Try a clearer scan or upload a text-based PDF or DOCX file."
)

OCR_FAILED_MESSAGE = (
    "OCR could not read this scanned PDF. Try a clearer scan or upload a "
    "text-based PDF or DOCX file."
)

OCR_CONFIG_MESSAGE = (
    "OCR is not configured correctly on this server. Upload a text-based "
    "PDF or DOCX file, or ask the site owner to check the OCR settings."
)

OCR_PROMPT = (
    "Extract all readable text from this resume exactly as it appears. "
    "Keep section headings, contact details, dates, skills and bullet "
    "points. Return plain text only, with no commentary, no Markdown "
    "fences and no extra notes. If the document contains no readable "
    "text, return an empty string."
)


class ResumeOcrError(ValueError):
    """Raised when a scanned PDF cannot be read. Safe to show to the user."""


class GeminiPdfOcr:
    """Reads a scanned PDF by sending it to Gemini as a document part."""

    name = "gemini"

    def __init__(self):
        api_key = settings.GEMINI_API_KEY

        if not api_key:
            raise ResumeOcrError(
                "This PDF appears to be scanned, and OCR is not configured "
                "on this server. Add GEMINI_API_KEY and set "
                "RESUME_OCR_PROVIDER=gemini, or upload a text-based PDF or "
                "DOCX file."
            )

        self.model = settings.GEMINI_MODEL

        if not self.model:
            raise ResumeOcrError(
                "OCR is not configured: GEMINI_MODEL is empty. Upload a "
                "text-based PDF or DOCX file."
            )

        try:
            from google import genai

            self.client = genai.Client(
                api_key=api_key,
                http_options=types.HttpOptions(
                    timeout=30000,
                    retry_options=types.HttpRetryOptions(attempts=1),
                ),
            )
        except Exception as exc:
            logger.warning(
                "Unable to initialize Gemini OCR: %s", type(exc).__name__
            )
            raise ResumeOcrError(
                "OCR is not available right now. Upload a text-based PDF "
                "or DOCX file and try again later."
            ) from None

    def extract_text(self, pdf_bytes):
        try:
            response = self.client.models.generate_content(
                model=self.model,
                contents=[
                    types.Part.from_bytes(
                        data=pdf_bytes,
                        mime_type="application/pdf",
                    ),
                    OCR_PROMPT,
                ],
                config=types.GenerateContentConfig(temperature=0.0),
            )
        except Exception as exc:
            logger.warning(
                "Gemini OCR request failed: %s", type(exc).__name__
            )
            raise ResumeOcrError(OCR_FAILED_MESSAGE) from None

        text = getattr(response, "text", None)

        if not isinstance(text, str) or not text.strip():
            raise ResumeOcrError(OCR_EMPTY_MESSAGE)

        return text.strip()


def _get_provider():
    name = (
        getattr(settings, "RESUME_OCR_PROVIDER", "off") or "off"
    ).strip().lower()

    if name in ("off", "none", "disabled"):
        return None

    if name == "gemini":
        return GeminiPdfOcr()

    raise ResumeOcrError(OCR_CONFIG_MESSAGE)


def extract_pdf_text_with_ocr(pdf_bytes):
    """
    Return the text of a scanned PDF using the configured OCR provider,
    or raise ResumeOcrError with a user-safe message.
    """

    provider = _get_provider()

    if provider is None:
        raise ResumeOcrError(OCR_DISABLED_MESSAGE)

    text = provider.extract_text(pdf_bytes)

    cleaned = (text or "").strip()[:MAX_OCR_TEXT_CHARS]

    if not cleaned:
        raise ResumeOcrError(OCR_EMPTY_MESSAGE)

    return cleaned
