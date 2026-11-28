"""Synthèse vocale : Azure Neural TTS (REST) ou navigateur (speechSynthesis)."""
from __future__ import annotations

from xml.sax.saxutils import escape

from ..config import get_settings
from ..http import HttpError, request
from .base import TtsEngine, VoiceUnavailable

# voix neuronales Azure par région linguistique (voir la liste officielle avant mise en production)
VOICES = {"ar-TN": "ar-TN-ReemNeural", "ar-DZ": "ar-DZ-AminaNeural", "ar-LY": "ar-LY-ImanNeural",
          "ar-SA": "ar-SA-ZariyahNeural", "fr-FR": "fr-FR-DeniseNeural", "en-US": "en-US-JennyNeural",
          "de-DE": "de-DE-KatjaNeural", "tr-TR": "tr-TR-EmelNeural"}


class AzureTts(TtsEngine):
    name = "azure"

    def __init__(self, s):
        self.key, self.region = s.azure_key, s.azure_region

    def synthesize(self, text, lang):
        from ..config import LANGS
        if not self.key:
            raise VoiceUnavailable("AZURE_SPEECH_KEY absente")
        loc = LANGS[lang]["voice"]
        ssml = (f"<speak version='1.0' xml:lang='{loc}'><voice name='{VOICES[loc]}'>"
                f"<prosody rate='-5%'>{escape(text)}</prosody></voice></speak>")
        try:
            _, _, audio = request(f"https://{self.region}.tts.speech.microsoft.com/cognitiveservices/v1", method="POST",
                                  data=ssml.encode("utf8"), timeout=20,
                                  headers={"Ocp-Apim-Subscription-Key": self.key, "Content-Type": "application/ssml+xml",
                                           "X-Microsoft-OutputFormat": "audio-24khz-48kbitrate-mono-mp3"})
        except HttpError as e:
            raise VoiceUnavailable(str(e)) from e
        return audio, "audio/mpeg"


class BrowserTts(TtsEngine):
    name = "browser"

    def synthesize(self, text, lang):
        raise VoiceUnavailable("synthèse gérée par le navigateur")


def get_tts() -> TtsEngine:
    s = get_settings()
    return AzureTts(s) if s.tts_provider == "azure" else BrowserTts()
