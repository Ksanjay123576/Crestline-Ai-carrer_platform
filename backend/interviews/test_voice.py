from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, override_settings
from django.urls import reverse
from rest_framework.test import APITestCase

from .models import (
    InterviewQuestion,
    InterviewResponse,
    InterviewSession,
)
from .transcription import (
    EmptyTranscriptError,
    GeminiAudioTranscriber,
    VoiceTranscriptionError,
    normalize_audio_mime,
    transcribe_audio,
)

User = get_user_model()


def audio_upload(
    name="answer.webm",
    content=b"fake-audio-bytes",
    content_type="audio/webm",
):
    return SimpleUploadedFile(name, content, content_type=content_type)


class VoiceTranscriptionApiTests(APITestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            username="voice_user",
            email="voice@example.com",
            password="Test@12345",
        )
        self.other_user = User.objects.create_user(
            username="other_voice_user",
            email="other-voice@example.com",
            password="Test@12345",
        )
        self.client.force_authenticate(user=self.user)

        self.question = InterviewQuestion.objects.create(
            question_text="Tell me about yourself.",
            category="hr",
            skill="Communication",
            difficulty="Easy",
        )
        self.session = InterviewSession.objects.create(
            user=self.user,
            job_role="Python Developer",
            status="in_progress",
        )
        self.response = InterviewResponse.objects.create(
            session=self.session,
            question=self.question,
            question_text=self.question.question_text,
        )
        self.url = reverse(
            "interview-voice-transcribe",
            args=[self.session.pk, self.response.pk],
        )

    def test_owner_transcribes_audio_and_does_not_auto_submit(self):
        with override_settings(
            VOICE_TRANSCRIPTION_PROVIDER="gemini",
            GEMINI_API_KEY="test-key",
            GEMINI_MODEL="gemini-test",
        ), patch("google.genai.Client") as client_class:
            client_class.return_value.models.generate_content.return_value = (
                SimpleNamespace(text="  I build Django APIs.  ")
            )

            response = self.client.post(
                self.url, {"audio": audio_upload()}, format="multipart"
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["transcript"], "I build Django APIs.")
        self.response.refresh_from_db()
        self.assertEqual(self.response.user_answer, "")

    def test_provider_off_returns_clear_503(self):
        response = self.client.post(
            self.url, {"audio": audio_upload()}, format="multipart"
        )

        self.assertEqual(response.status_code, 503)
        self.assertIn("not configured", response.data["detail"])

    def test_provider_failure_does_not_leak_details(self):
        with override_settings(
            VOICE_TRANSCRIPTION_PROVIDER="gemini",
            GEMINI_API_KEY="test-key",
            GEMINI_MODEL="gemini-test",
        ), patch("google.genai.Client") as client_class:
            client_class.return_value.models.generate_content.side_effect = (
                RuntimeError("secret upstream detail")
            )

            response = self.client.post(
                self.url, {"audio": audio_upload()}, format="multipart"
            )

        self.assertEqual(response.status_code, 503)
        self.assertIn("Please try again", response.data["detail"])
        self.assertNotIn("secret upstream detail", response.data["detail"])

    def test_empty_transcript_returns_400(self):
        with override_settings(
            VOICE_TRANSCRIPTION_PROVIDER="gemini",
            GEMINI_API_KEY="test-key",
            GEMINI_MODEL="gemini-test",
        ), patch("google.genai.Client") as client_class:
            client_class.return_value.models.generate_content.return_value = (
                SimpleNamespace(text="   ")
            )

            response = self.client.post(
                self.url, {"audio": audio_upload()}, format="multipart"
            )

        self.assertEqual(response.status_code, 400)
        self.assertIn("No speech", response.data["detail"])

    def test_other_user_cannot_transcribe(self):
        self.client.force_authenticate(self.other_user)

        response = self.client.post(
            self.url, {"audio": audio_upload()}, format="multipart"
        )

        self.assertEqual(response.status_code, 404)

    def test_anonymous_user_cannot_transcribe(self):
        self.client.force_authenticate(None)

        response = self.client.post(
            self.url, {"audio": audio_upload()}, format="multipart"
        )

        self.assertEqual(response.status_code, 401)

    def test_missing_audio_is_rejected(self):
        response = self.client.post(self.url, {}, format="multipart")

        self.assertEqual(response.status_code, 400)
        self.assertIn("audio", response.data)

    def test_non_audio_file_is_rejected(self):
        response = self.client.post(
            self.url,
            {
                "audio": audio_upload(
                    "notes.txt",
                    b"not audio",
                    content_type="text/plain",
                )
            },
            format="multipart",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("audio", response.data)

    @override_settings(VOICE_MAX_AUDIO_BYTES=4)
    def test_oversized_audio_is_rejected(self):
        response = self.client.post(
            self.url,
            {"audio": audio_upload(content=b"12345")},
            format="multipart",
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("too large", response.data["audio"][0].lower())

    def test_pending_session_cannot_be_transcribed(self):
        self.session.status = "pending"
        self.session.save(update_fields=["status"])

        response = self.client.post(
            self.url, {"audio": audio_upload()}, format="multipart"
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("not currently active", response.data["detail"])

    def test_already_answered_response_cannot_be_transcribed(self):
        self.response.user_answer = "Already answered."
        self.response.save(update_fields=["user_answer"])

        response = self.client.post(
            self.url, {"audio": audio_upload()}, format="multipart"
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("already been submitted", response.data["detail"])

    def test_unknown_response_returns_404(self):
        url = reverse(
            "interview-voice-transcribe",
            args=[self.session.pk, 999999],
        )

        response = self.client.post(
            url, {"audio": audio_upload()}, format="multipart"
        )

        self.assertEqual(response.status_code, 404)


class AudioMimeTests(SimpleTestCase):

    def test_codec_suffix_is_stripped(self):
        self.assertEqual(
            normalize_audio_mime("audio/webm;codecs=opus", "answer.webm"),
            "audio/webm",
        )

    def test_extension_is_used_when_content_type_is_generic(self):
        self.assertEqual(
            normalize_audio_mime("application/octet-stream", "answer.wav"),
            "audio/wav",
        )

    def test_non_audio_files_are_rejected(self):
        for content_type, name in (
            ("text/plain", "notes.txt"),
            ("application/pdf", "answer.pdf"),
            ("audio/mpeg", "answer.exe"),
        ):
            with self.subTest(name=name):
                with self.assertRaises(ValueError):
                    normalize_audio_mime(content_type, name)


class TranscriptionServiceTests(SimpleTestCase):

    @override_settings(VOICE_TRANSCRIPTION_PROVIDER="off")
    def test_off_provider_is_rejected_with_clear_message(self):
        with self.assertRaises(VoiceTranscriptionError) as caught:
            transcribe_audio(b"audio", "audio/webm")

        self.assertIn("not configured", str(caught.exception))

    @override_settings(VOICE_TRANSCRIPTION_PROVIDER="other")
    def test_unknown_provider_is_rejected(self):
        with self.assertRaises(VoiceTranscriptionError):
            transcribe_audio(b"audio", "audio/webm")

    @override_settings(
        VOICE_TRANSCRIPTION_PROVIDER="gemini",
        GEMINI_API_KEY="",
    )
    def test_gemini_without_key_gives_safe_message(self):
        with self.assertRaises(VoiceTranscriptionError) as caught:
            GeminiAudioTranscriber()

        self.assertIn("not configured", str(caught.exception))

    @override_settings(
        VOICE_TRANSCRIPTION_PROVIDER="gemini",
        GEMINI_API_KEY="test-key",
        GEMINI_MODEL="gemini-test",
    )
    @patch("google.genai.Client")
    def test_gemini_transcribes_audio_with_mime_type(self, client_class):
        client = MagicMock()
        client.models.generate_content.return_value = SimpleNamespace(
            text="  My answer about Django.  "
        )
        client_class.return_value = client

        result = transcribe_audio(b"audio-bytes", "audio/webm")

        self.assertEqual(result, "My answer about Django.")
        call = client.models.generate_content.call_args
        self.assertEqual(call.kwargs["model"], "gemini-test")
        part = call.kwargs["contents"][0]
        self.assertEqual(part.inline_data.mime_type, "audio/webm")

    @override_settings(
        VOICE_TRANSCRIPTION_PROVIDER="gemini",
        GEMINI_API_KEY="test-key",
        GEMINI_MODEL="gemini-test",
    )
    @patch("google.genai.Client")
    def test_gemini_empty_transcript_raises_empty_error(self, client_class):
        client_class.return_value.models.generate_content.return_value = (
            SimpleNamespace(text="  ")
        )

        with self.assertRaises(EmptyTranscriptError):
            transcribe_audio(b"audio-bytes", "audio/webm")

    @override_settings(
        VOICE_TRANSCRIPTION_PROVIDER="gemini",
        GEMINI_API_KEY="test-key",
        GEMINI_MODEL="gemini-test",
    )
    @patch("google.genai.Client")
    def test_gemini_error_is_wrapped_without_leaking_details(
        self, client_class
    ):
        client_class.return_value.models.generate_content.side_effect = (
            RuntimeError("secret upstream detail")
        )

        with self.assertRaises(VoiceTranscriptionError) as caught:
            transcribe_audio(b"audio-bytes", "audio/webm")

        self.assertNotIn("secret upstream detail", str(caught.exception))

    @override_settings(
        VOICE_TRANSCRIPTION_PROVIDER="gemini",
        GEMINI_API_KEY="test-key",
        GEMINI_MODEL="gemini-test",
    )
    @patch("google.genai.Client")
    def test_very_long_transcript_is_capped(self, client_class):
        client_class.return_value.models.generate_content.return_value = (
            SimpleNamespace(text="a" * 50000)
        )

        result = transcribe_audio(b"audio-bytes", "audio/webm")

        self.assertLessEqual(len(result), 10000)
