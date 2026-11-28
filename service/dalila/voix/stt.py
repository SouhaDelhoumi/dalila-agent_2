"""Reconnaissance vocale : Azure Speech (REST), Whisper local (faster-whisper), ou navigateur."""
from __future__ import annotations

from ..config import LANGS, get_settings
from ..http import HttpError, request
from .base import SttEngine, Transcript, VoiceUnavailable


class AzureStt(SttEngine):
    """API REST « audio court » (≤ 60 s) : un fichier WAV PCM 16 kHz mono ou OGG/Opus."""
    name = "azure"

    def __init__(self, s):
        self.key, self.region = s.azure_key, s.azure_region

    def transcribe(self, audio, mime, lang):
        if not self.key:
            raise VoiceUnavailable("AZURE_SPEECH_KEY absente")
        loc = LANGS[lang]["voice"]
        url = (f"https://{self.region}.stt.speech.microsoft.com/speech/recognition/conversation/"
               f"cognitiveservices/v1?language={loc}&format=simple")
        ctype = "audio/ogg; codecs=opus" if "ogg" in mime else "audio/wav; codecs=audio/pcm; samplerate=16000"
        try:
            import json
            _, _, body = request(url, method="POST", data=audio, timeout=20,
                                 headers={"Ocp-Apim-Subscription-Key": self.key, "Content-Type": ctype,
                                          "Accept": "application/json"})
            data = json.loads(body)
        except (HttpError, ValueError) as e:
            raise VoiceUnavailable(str(e)) from e
        if data.get("RecognitionStatus") != "Success":
            raise VoiceUnavailable("rien reconnu : " + str(data.get("RecognitionStatus")))
        return Transcript(data.get("DisplayText", ""), lang)


class WhisperLocalStt(SttEngine):                                    # pragma: no cover (modèle volumineux)
    """Whisper hébergé chez l'AFI (BNF8 : l'audio ne quitte pas le serveur). Modèle ctranslate2,
    par ex. une variante affinée sur le tunisien, dans WHISPER_MODEL_DIR."""
    name = "whisper_local"
    _model = None

    def __init__(self, s):
        self.dir = s.whisper_dir

    def transcribe(self, audio, mime, lang):
        try:
            import io
            from faster_whisper import WhisperModel
            if WhisperLocalStt._model is None:
                WhisperLocalStt._model = WhisperModel(self.dir, device="cpu", compute_type="int8")
            code = {"tn": "ar", "dz": "ar", "ly": "ar"}.get(lang, lang)
            segs, _ = WhisperLocalStt._model.transcribe(io.BytesIO(audio), language=code, vad_filter=True)
            return Transcript(" ".join(s.text for s in segs).strip(), lang)
        except Exception as e:
            raise VoiceUnavailable(str(e)) from e


class BrowserStt(SttEngine):
    """Pas de traitement serveur : c'est le navigateur (Web Speech API) qui transcrit."""
    name = "browser"

    def transcribe(self, audio, mime, lang):
        raise VoiceUnavailable("reconnaissance gérée par le navigateur")


def get_stt() -> SttEngine:
    s = get_settings()
    return {"azure": AzureStt, "whisper_local": WhisperLocalStt}.get(s.stt_provider, lambda _s: BrowserStt())(s)
