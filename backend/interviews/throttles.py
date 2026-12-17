from rest_framework.throttling import UserRateThrottle


class VoiceTranscribeRateThrottle(UserRateThrottle):
    """Counted per signed-in user; protects paid transcription calls."""

    scope = "voice_transcribe"
