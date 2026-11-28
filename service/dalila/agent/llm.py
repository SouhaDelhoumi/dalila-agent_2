"""Moteurs d'IA interchangeables : Gemini (cloud), Ollama (local), ou aucun (BNF4, BNF10).

Toute erreur réseau/quota devient `LLMUnavailable` : l'appelant retombe sur la réponse
déterministe, jamais sur un message d'erreur brut.
"""
from __future__ import annotations

from ..config import get_settings
from ..http import HttpError, post_json


class LLMUnavailable(RuntimeError):
    pass


class NullLLM:
    name = "none"

    def generate(self, system: str, user: str, max_tokens: int = 700) -> str:
        raise LLMUnavailable("aucun moteur d'IA configuré")


class GeminiLLM:
    name = "gemini"

    def __init__(self, s):
        self.key, self.model = s.gemini_key, s.gemini_model

    def generate(self, system: str, user: str, max_tokens: int = 700) -> str:
        if not self.key:
            raise LLMUnavailable("GEMINI_API_KEY absente")
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent"
        payload = {"systemInstruction": {"parts": [{"text": system}]},
                   "contents": [{"role": "user", "parts": [{"text": user}]}],
                   "generationConfig": {"temperature": 0.2, "maxOutputTokens": max_tokens}}
        try:
            data = post_json(url, payload, headers={"x-goog-api-key": self.key}, timeout=25)
            return "".join(p.get("text", "") for p in data["candidates"][0]["content"]["parts"]).strip()
        except (HttpError, KeyError, IndexError) as e:
            raise LLMUnavailable(str(e)) from e


class OllamaLLM:
    name = "ollama"

    def __init__(self, s):
        self.url, self.model = s.ollama_url.rstrip("/"), s.ollama_model

    def generate(self, system: str, user: str, max_tokens: int = 700) -> str:
        payload = {"model": self.model, "stream": False, "options": {"temperature": 0.2, "num_predict": max_tokens},
                   "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
        try:
            return post_json(f"{self.url}/api/chat", payload, timeout=60)["message"]["content"].strip()
        except (HttpError, KeyError) as e:
            raise LLMUnavailable(str(e)) from e


def get_llm():
    s = get_settings()
    return {"gemini": GeminiLLM, "ollama": OllamaLLM}.get(s.llm_provider, lambda _s: NullLLM())(s)
