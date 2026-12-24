"""Enterprise license gate for Ironrule (`ironrule`).

OSS core code in ``src/`` must never import this module unconditionally.
Provide ``IRONRULE_LICENSE_KEY`` via environment or KMS — never commit keys.
"""

from __future__ import annotations

import os


class EnterpriseFeatureUnavailable(RuntimeError):
    """Raised when an ee/ feature is invoked without a valid license key."""


def is_enterprise_enabled() -> bool:
    return bool(os.environ.get("IRONRULE_LICENSE_KEY", "").strip())


def require_enterprise(feature: str) -> None:
    if not is_enterprise_enabled():
        raise EnterpriseFeatureUnavailable(
            f"Enterprise feature '{feature}' requires IRONRULE_LICENSE_KEY to be set."
        )
