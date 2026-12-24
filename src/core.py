"""Starter core module for ironrule."""
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class ProductManifest:
    slug: str = 'ironrule'
    brand: str = 'Ironrule'
    license_model: str = 'open-core'
    primary_moats: tuple[str, ...] = ('process_power', 'proprietary_resources', 'brand_trust')


def get_manifest() -> ProductManifest:
    return ProductManifest()


def verify_governance_files(repo_root: Path) -> bool:
    req = ["AGENTS.md","CLAUDE.md","PROJECT_SPEC.md","docs/MOAT.md","docs/THREAT_MODEL.md","docs/strategy/moat_register.yaml"]
    return all((repo_root / r).is_file() for r in req)
