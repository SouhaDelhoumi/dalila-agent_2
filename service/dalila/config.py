"""Configuration centrale : tout vient de l'environnement (BNF9, BNF10).

Aucun module ne lit os.environ directement : ils passent par `get_settings()`.
Changer de moteur d'IA, de voix ou de langue active = changer une variable,
jamais le code.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from functools import lru_cache

# Langues du cahier des charges (section IV.3). Le code `lang` est celui de l'API ;
# `bcp47` est l'étiquette utilisée dans l'ontologie (aeb = tunisien, arq = algérien,
# ayl = libyen) ; `voice` est le code régional pour la voix.
LANGS = {
    "tn": {"bcp47": "aeb", "voice": "ar-TN", "rtl": True,  "name": "Tunisien"},
    "fr": {"bcp47": "fr",  "voice": "fr-FR", "rtl": False, "name": "Français"},
    "en": {"bcp47": "en",  "voice": "en-US", "rtl": False, "name": "English"},
    "ar": {"bcp47": "ar",  "voice": "ar-SA", "rtl": True,  "name": "العربية"},
    "dz": {"bcp47": "arq", "voice": "ar-DZ", "rtl": True,  "name": "Algérien"},
    "ly": {"bcp47": "ayl", "voice": "ar-LY", "rtl": True,  "name": "Libyen"},
    "de": {"bcp47": "de",  "voice": "de-DE", "rtl": False, "name": "Deutsch"},
    "tr": {"bcp47": "tr",  "voice": "tr-TR", "rtl": False, "name": "Türkçe"},
}

# Correspondance com_id (table zone_commodites) -> catégorie métier.
# Déduit des données du dump : 1-5 sont des distances en km (aéroport, port, gare,
# autoroute, route), 6 = électricité (Kva), 7 = eau (m3/j), 8 = gaz (bar),
# 10 = GMG, 11 = téléphone (paires), 12 = assainissement (OTC).
COMMODITES = {1: "aeroport", 2: "port", 3: "gare", 4: "autoroute", 5: "route",
              6: "electricite", 7: "eau", 8: "gaz", 10: "gmg", 11: "telephone",
              12: "assainissement"}

# Gouvernorats : ids AFI déduits des noms de zones du dump (ex. gouv 6 = Bizerte).
GOUVERNORATS = {1: "Tunis", 2: "Ariana", 3: "Ben Arous", 4: "Manouba", 5: "Béja",
                6: "Bizerte", 7: "Gabès", 8: "Gafsa", 9: "Jendouba", 10: "Kairouan",
                11: "Kasserine", 12: "Kébili", 13: "Le Kef", 14: "Mahdia",
                15: "Médenine", 16: "Monastir", 17: "Nabeul", 18: "Sidi Bouzid",
                19: "Siliana", 20: "Sfax", 21: "Sousse", 22: "Tataouine",
                23: "Tozeur", 24: "Zaghouan"}


def _b(name: str, default: str = "false") -> bool:
    return os.environ.get(name, default).lower() in ("1", "true", "yes", "oui")


@dataclass
class Settings:
    base_dir: str = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    service_token: str = field(default_factory=lambda: os.environ.get("SERVICE_TOKEN", ""))
    admin_token: str = field(default_factory=lambda: os.environ.get("ADMIN_TOKEN", ""))
    db_url: str = field(default_factory=lambda: os.environ.get("DB_URL", "sqlite:///dalila_dev.sqlite"))
    llm_provider: str = field(default_factory=lambda: os.environ.get("LLM_PROVIDER", "none"))
    gemini_key: str = field(default_factory=lambda: os.environ.get("GEMINI_API_KEY", ""))
    gemini_model: str = field(default_factory=lambda: os.environ.get("GEMINI_MODEL", "gemini-2.5-flash"))
    ollama_url: str = field(default_factory=lambda: os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434"))
    ollama_model: str = field(default_factory=lambda: os.environ.get("OLLAMA_MODEL", "qwen2.5:7b"))
    stt_provider: str = field(default_factory=lambda: os.environ.get("STT_PROVIDER", "browser"))
    tts_provider: str = field(default_factory=lambda: os.environ.get("TTS_PROVIDER", "browser"))
    azure_key: str = field(default_factory=lambda: os.environ.get("AZURE_SPEECH_KEY", ""))
    azure_region: str = field(default_factory=lambda: os.environ.get("AZURE_SPEECH_REGION", "westeurope"))
    whisper_dir: str = field(default_factory=lambda: os.environ.get("WHISPER_MODEL_DIR", ""))
    embedding_backend: str = field(default_factory=lambda: os.environ.get("EMBEDDING_BACKEND", "tfidf"))
    semantic_threshold: float = field(default_factory=lambda: float(os.environ.get("SEMANTIC_THRESHOLD", "0.22")))
    learn_min_sessions: int = field(default_factory=lambda: int(os.environ.get("LEARN_MIN_SESSIONS", "3")))
    learn_auto_publish: bool = field(default_factory=lambda: _b("LEARN_AUTO_PUBLISH", "true"))
    lot_disponible_sql: str = field(default_factory=lambda: os.environ.get(
        "LOT_DISPONIBLE_SQL", "LOT_ETAT = 1 AND COALESCE(LOT_PROMOTEUR,'') = '' AND LOT_SUP_LOTIS > 0"))
    zone_visible_sql: str = field(default_factory=lambda: os.environ.get("ZONE_VISIBLE_SQL", "zone_show = 1"))
    contact_phones: str = field(default_factory=lambda: os.environ.get("AFI_CONTACT_PHONES", "+216 260 124 71 / +216 242 124 71"))
    contact_email: str = field(default_factory=lambda: os.environ.get("AFI_CONTACT_EMAIL", "afi@afi.nat.tn"))
    active_langs: tuple = field(default_factory=lambda: tuple(
        os.environ.get("ACTIVE_LANGS", ",".join(LANGS)).split(",")))
    text_budget_s: int = 35                    # BNF2
    max_message_chars: int = 500                # F01
    max_history: int = 20                       # IV.2
    avis_negatif: tuple = (0, -1)               # encodage de chatbot_logs.avis (1 = utile)

    @property
    def data_dir(self) -> str:
        return os.path.join(self.base_dir, "data")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


def reset_settings() -> None:          # utile pour les tests
    get_settings.cache_clear()
