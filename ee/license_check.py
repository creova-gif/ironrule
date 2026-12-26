"""Enterprise license gate for Ironrule (`ironrule`).

OSS core code in ``src/`` must never import this module unconditionally.
Provide ``IRONRULE_LICENSE_KEY`` via environment or KMS — never commit
customer keys.

Key format: ``irl_<b64url(payload)>.<b64url(hmac-sha256)>`` where the
payload is JSON {"licensee", "features": [...], "expires": "YYYY-MM-DD"}.
Verification is symmetric (HMAC), which makes the embedded issuer secret
obfuscation-grade: anyone with the source can mint keys. That is a
deliberate speed bump for honest customers, not piracy protection —
proper asymmetric signing (Ed25519, public key shipped) is roadmap and
needs a crypto dependency the OSS core currently avoids. See
docs/THREAT_MODEL.md.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
from dataclasses import dataclass
from datetime import date
from typing import Any

# Obfuscation-grade issuer secret; see module docstring + THREAT_MODEL.
_ISSUER_SECRET = bytes.fromhex(
    "9f3a1c7e52b84d06e19f4a8c35d7261b48f90e2c6a5d3b7491e08f6c2a4d5b7e")
_ENV_VAR = "IRONRULE_LICENSE_KEY"


class EnterpriseFeatureUnavailable(RuntimeError):
    """Raised when an ee/ feature is invoked without a valid license key."""


@dataclass(frozen=True)
class LicenseInfo:
    licensee: str
    features: tuple[str, ...]
    expires: str
    valid: bool
    reason: str


def _b64e(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def _b64d(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def mint_license(
    licensee: str,
    features: list[str] | tuple[str, ...],
    expires: str,
    *,
    secret: bytes = _ISSUER_SECRET,
) -> str:
    """Mint a signed license key (issuer-side; also used for dev keys)."""
    date.fromisoformat(expires)  # raises ValueError on malformed dates
    payload = {"licensee": licensee, "features": sorted(features),
               "expires": expires}
    body = _b64e(json.dumps(payload, sort_keys=True,
                            separators=(",", ":")).encode())
    sig = _b64e(hmac.new(secret, body.encode(), hashlib.sha256).digest())
    return f"irl_{body}.{sig}"


def inspect_license(
    key: str, *, secret: bytes = _ISSUER_SECRET, today: date | None = None
) -> LicenseInfo:
    """Decode and validate a license key; never raises."""
    today = today or date.today()
    try:
        body, sig = key.removeprefix("irl_").split(".", 1)
        expected = _b64e(
            hmac.new(secret, body.encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(sig, expected):
            return LicenseInfo("", (), "", False, "invalid signature")
        data: dict[str, Any] = json.loads(_b64d(body))
        licensee = str(data["licensee"])
        features = tuple(str(f) for f in data["features"])
        expires = str(data["expires"])
        expiry = date.fromisoformat(expires)
    except (ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
        return LicenseInfo("", (), "", False, f"malformed key: {exc}")
    if expiry < today:
        return LicenseInfo(licensee, features, expires, False,
                           f"expired {expires}")
    return LicenseInfo(licensee, features, expires, True, "valid")


def _feature_allowed(feature: str, licensed: tuple[str, ...]) -> bool:
    return any(
        entry == "*" or entry == feature
        or (entry.endswith(":*") and feature.startswith(entry[:-1]))
        for entry in licensed
    )


def _feature_error(feature: str) -> str | None:
    """None when the key covers ``feature``, else a human-readable reason."""
    key = os.environ.get(_ENV_VAR, "").strip()
    if not key:
        return f"Enterprise feature '{feature}' requires {_ENV_VAR} to be set."
    info = inspect_license(key)
    if not info.valid:
        return (f"Enterprise feature '{feature}' rejected license key: "
                f"{info.reason}.")
    if not _feature_allowed(feature, info.features):
        return f"License for '{info.licensee}' does not cover '{feature}'."
    return None


def is_enterprise_enabled(feature: str | None = None) -> bool:
    """True when a valid key covers ``feature`` (or any feature if None)."""
    key = os.environ.get(_ENV_VAR, "").strip()
    if not key:
        return False
    info = inspect_license(key)
    if not info.valid:
        return False
    return feature is None or _feature_allowed(feature, info.features)


def require_enterprise(feature: str) -> None:
    reason = _feature_error(feature)
    if reason is not None:
        raise EnterpriseFeatureUnavailable(reason)
