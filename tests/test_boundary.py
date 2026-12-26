"""Boundary and secret hygiene tests (THREAT_MODEL controls).

- src/ must never import or reference ee/ (ADR-001 licensing boundary).
- No hardcoded secrets in shipped code/data (THREAT_MODEL control).
"""
import re
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

_EE_REF = re.compile(r"^\s*(from|import)\s+ee\b|(?<![\w])ee\.")

_SECRET_PATTERNS = (
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY"),
    re.compile(r"sk-[a-zA-Z0-9]{20,}"),
    re.compile(r"ghp_[a-zA-Z0-9]{36}"),
    re.compile(r"xox[baprs]-[a-zA-Z0-9-]{10,}"),
    re.compile(r"IRONRULE_LICENSE_KEY\s*=\s*[\"']\S+[\"']"),
)

_SCANNED_DIRS = ("src", "ee", "evals", "benchmarks")
_SCANNED_EXT = {".py", ".json", ".md", ".txt", ".toml", ".yaml", ".yml"}


def _iter_files(dirs= _SCANNED_DIRS):
    for dirname in dirs:
        for path in sorted((REPO_ROOT / dirname).rglob("*")):
            if path.is_file() and path.suffix in _SCANNED_EXT \
                    and "__pycache__" not in path.parts:
                yield path


class TestEeBoundary(unittest.TestCase):
    def test_src_never_references_ee(self):
        offenders = []
        for path in _iter_files(("src",)):
            for no, line in enumerate(path.read_text().splitlines(), 1):
                if _EE_REF.search(line):
                    offenders.append(f"{path.name}:{no}")
        self.assertEqual(offenders, [])


class TestNoHardcodedSecrets(unittest.TestCase):
    def test_no_secret_patterns_in_shipped_code(self):
        offenders = []
        for path in _iter_files():
            text = path.read_text(encoding="utf-8", errors="replace")
            for pattern in _SECRET_PATTERNS:
                if pattern.search(text):
                    offenders.append(f"{path.relative_to(REPO_ROOT)}")
                    break
        self.assertEqual(offenders, [])


if __name__ == "__main__":
    unittest.main()
