"""Tests for signed license keys (ee/license_check.py) and the license CLI."""
import io
import os
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date, timedelta
from unittest.mock import patch

from ee.license_check import (
    EnterpriseFeatureUnavailable,
    inspect_license,
    is_enterprise_enabled,
    mint_license,
    require_enterprise,
)
from ironrule.cli import EXIT_BLOCKED, EXIT_ERROR, main


def run_cli(argv):
    out, err = io.StringIO(), io.StringIO()
    with patch("sys.stdin", io.StringIO("")), \
            redirect_stdout(out), redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


class TestLicenseKeys(unittest.TestCase):
    def test_mint_inspect_roundtrip(self):
        key = mint_license("Acme", ["rulepack:*", "drift-monitoring"],
                           "2030-06-30")
        info = inspect_license(key)
        self.assertTrue(info.valid)
        self.assertEqual(info.licensee, "Acme")
        self.assertEqual(info.features,
                         ("drift-monitoring", "rulepack:*"))
        self.assertEqual(info.expires, "2030-06-30")

    def test_tampered_payload_rejected(self):
        key = mint_license("Acme", ["*"], "2030-01-01")
        body, sig = key.removeprefix("irl_").split(".", 1)
        forged = f"irl_{body[:-2]}aa.{sig}"
        self.assertFalse(inspect_license(forged).valid)
        self.assertIn("signature", inspect_license(forged).reason)

    def test_wrong_secret_rejected(self):
        forged = mint_license("Acme", ["*"], "2030-01-01",
                              secret=b"attacker-key")
        info = inspect_license(forged)
        self.assertFalse(info.valid)
        self.assertIn("signature", info.reason)

    def test_expired_rejected(self):
        yesterday = (date.today() - timedelta(days=1)).isoformat()
        info = inspect_license(mint_license("Acme", ["*"], yesterday))
        self.assertFalse(info.valid)
        self.assertIn("expired", info.reason)

    def test_malformed_rejected(self):
        for bad in ("", "test-license-key", "irl_garbage",
                    "irl_!!!.!!!"):
            self.assertFalse(inspect_license(bad).valid, bad)

    @patch.dict(os.environ, {}, clear=True)
    def test_no_key_blocks_enterprise(self):
        self.assertFalse(is_enterprise_enabled())
        with self.assertRaises(EnterpriseFeatureUnavailable):
            require_enterprise("drift-monitoring")

    def test_feature_scoping(self):
        key = mint_license("Acme", ["rulepack:*"], "2030-01-01")
        with patch.dict(os.environ, {"IRONRULE_LICENSE_KEY": key}):
            self.assertTrue(is_enterprise_enabled("rulepack:fintech"))
            self.assertFalse(is_enterprise_enabled("evidence-packs"))
            require_enterprise("rulepack:medtech")
            with self.assertRaises(EnterpriseFeatureUnavailable) as ctx:
                require_enterprise("evidence-packs")
            self.assertIn("Acme", str(ctx.exception))

    def test_wildcard_covers_everything(self):
        key = mint_license("Acme", ["*"], "2030-01-01")
        with patch.dict(os.environ, {"IRONRULE_LICENSE_KEY": key}):
            self.assertTrue(is_enterprise_enabled("anything"))

    @patch.dict(os.environ, {"IRONRULE_LICENSE_KEY": "unsigned-key"})
    def test_unsigned_env_key_rejected(self):
        self.assertFalse(is_enterprise_enabled())
        with self.assertRaises(EnterpriseFeatureUnavailable) as ctx:
            require_enterprise("drift-monitoring")
        self.assertIn("malformed key", str(ctx.exception))


class TestLicenseCli(unittest.TestCase):
    def test_mint_prints_key(self):
        code, out, _ = run_cli(
            ["license", "mint", "--licensee", "Acme",
             "--features", "rulepack:*", "--expires", "2030-01-01"])
        self.assertEqual(code, 0)
        key = out.strip()
        self.assertTrue(key.startswith("irl_"))
        self.assertTrue(inspect_license(key).valid)

    def test_mint_missing_args_errors(self):
        code, _, err = run_cli(["license", "mint", "--licensee", "Acme"])
        self.assertEqual(code, EXIT_ERROR)
        self.assertIn("--features", err)

    def test_inspect_valid_key(self):
        key = mint_license("Acme", ["*"], "2030-01-01")
        code, out, _ = run_cli(["license", "inspect", key])
        self.assertEqual(code, 0)
        self.assertIn("Acme", out)
        self.assertIn("valid", out)

    def test_inspect_invalid_key_blocks(self):
        code, out, _ = run_cli(["license", "inspect", "irl_bad.sig"])
        self.assertEqual(code, EXIT_BLOCKED)
        self.assertIn("INVALID", out)

    def test_inspect_no_key_errors(self):
        code, _, _ = run_cli(["license", "inspect"])
        self.assertEqual(code, EXIT_ERROR)


if __name__ == "__main__":
    unittest.main()
