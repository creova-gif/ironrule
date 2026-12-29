# RELEASE_READINESS — ironrule v0.1.0

## Gate status

| Gate | State | Notes |
|---|---|---|
| 1 Product completeness | PASS | full CLI surface shipped; no production-facing fakes (see PRODUCT_AUDIT) |
| 2 Architecture | PASS | ADR-001 boundary enforced + documented (PRODUCT_ARCHITECTURE) |
| 3 Brand | PASS | Paper kit built + audited (DESIGN_SYSTEM_AUDIT) |
| 4 UI/UX | PASS (scoped) | product is a CLI — TUI-quality output, structured JSON, SARIF/JUnit for GUI consumers; `site/` verified at 1440/390 with a11y basics |
| 5 Marketing | PASS (pending deploy) | `site/` implements Paper 04a + OG/social + llms.txt/pricing.md/robots/sitemap; EARLY_TRACTION plan written; deploy needs host + remote |
| 6 Repository | PASS | docs/ADR/CI/PR+issue templates/CODEOWNERS complete; no remote yet |
| 7 Quality | PASS | 185 tests, self-verifying dogfood, cargo build in CI |
| 8 Release | BLOCKED(external) | needs git remote + credentials to publish |

## To publish

```bash
git remote add origin <url>
git push -u origin main --tags        # pushes v0.1.0
python3 -m build && twine upload dist/*   # PyPI (needs account)
git tag v1 && git push origin v1      # floating tag for the action
```

## Assumptions to confirm at publish

- `site/` links assume the public repo will live at
  `github.com/justinmafie/ironrule` — update if the remote lands elsewhere.
- Action example references `justinmafie/ironrule@v1` — create the `v1`
  floating tag at first stable push.

## Honest limitations carried into release

- Structural diff is heuristic construct extraction, not tree-sitter.
- License keys are HMAC obfuscation-grade (THREAT_MODEL documents this;
  Ed25519 + shipped pubkey is the roadmap).
- `ee/drift.py` / `ee/evidence.py` are minimal helpers, not a monitoring
  platform — the /ee wedge is licensing + vertical packs today.
