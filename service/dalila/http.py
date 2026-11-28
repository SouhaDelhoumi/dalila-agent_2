"""Mini client HTTP (bibliothèque standard) : évite une dépendance et se teste facilement."""
from __future__ import annotations

import json
import urllib.error
import urllib.request


class HttpError(RuntimeError):
    pass


def request(url: str, *, method="GET", headers=None, data: bytes | None = None, timeout=15):
    req = urllib.request.Request(url, data=data, method=method, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:   # nosec - URL issues de la config
            return r.status, dict(r.headers), r.read()
    except urllib.error.HTTPError as e:
        raise HttpError(f"HTTP {e.code} sur {url}") from e
    except Exception as e:  # réseau, DNS, timeout
        raise HttpError(f"{type(e).__name__}: {e}") from e


def post_json(url: str, payload: dict, headers=None, timeout=30) -> dict:
    h = {"Content-Type": "application/json", **(headers or {})}
    _, _, body = request(url, method="POST", headers=h, data=json.dumps(payload).encode(), timeout=timeout)
    return json.loads(body.decode("utf8"))
