"""
Encryption for the Command Center data. The repository and its GitHub Pages site are public, so the dashboard data is
only ever published encrypted: AES-256-GCM with a key derived from the dashboard PIN or passphrase (PBKDF2-HMAC-SHA256).
The browser (stats.html) derives the same key with WebCrypto and decrypts locally. The passphrase comes from the
STATS_PASSPHRASE environment variable (a GitHub Actions secret); it is never written to the repository.
"""

import base64
import json
import os

ITERATIONS = 600_000
FORMAT = "sc-stats-enc/1"


def _key(passphrase: str, salt: bytes) -> bytes:
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
    return PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=ITERATIONS).derive(passphrase.encode("utf-8"))


def encrypt(obj, passphrase: str) -> dict:
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    salt, iv = os.urandom(16), os.urandom(12)
    ct = AESGCM(_key(passphrase, salt)).encrypt(iv, json.dumps(obj, separators=(",", ":")).encode("utf-8"), None)
    b64 = lambda b: base64.b64encode(b).decode("ascii")
    return {"format": FORMAT, "kdf": "PBKDF2-SHA256", "iterations": ITERATIONS, "salt": b64(salt), "iv": b64(iv), "ct": b64(ct)}


def decrypt(blob: dict, passphrase: str):
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    if not isinstance(blob, dict) or blob.get("format") != FORMAT:
        raise ValueError("not an encrypted stats file")
    d = lambda k: base64.b64decode(blob[k])
    key = _key(passphrase, d("salt")) if blob.get("iterations") == ITERATIONS else None
    if key is None:
        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
        key = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=d("salt"), iterations=int(blob["iterations"])).derive(passphrase.encode("utf-8"))
    return json.loads(AESGCM(key).decrypt(d("iv"), d("ct"), None).decode("utf-8"))
