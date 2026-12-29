# RELEASE_READINESS — ironrule v0.1.0

## Gate status

| Gate | State | Notes |
|---|---|---|
| 1 Product completeness | PASS | full CLI surface shipped; no production-facing fakes (see PRODUCT_AUDIT) |
| 2 Architecture | PASS | ADR-001 boundary enforced + documented (PRODUCT_ARCHITECTURE) |
| 3 Brand | PASS | Paper kit built + audited (DESIGN_SYSTEM_AUDIT) |
| 4 UI/UX | PASS (scoped) | product is a CLI — TUI-quality output, structured JSON, SARIF/JUnit for GUI consumers; `site/` verified at 1440/390 with a11y basics |
| 5 Marketing | PASS | `site/` implements Paper 04a + OG/social + llms.txt/pricing.md/robots/sitemap; EARLY_TRACTION plan written; deployed to GitHub Pages |
| 6 Repository | PASS | docs/ADR/CI/PR+issue templates/CODEOWNERS complete; pushed to github.com/creova-gif/ironrule |
| 7 Quality | PASS | 185 tests, self-verifying dogfood, cargo build in CI |
| 8 Release | IN PROGRESS | pushed + tagged (v0.1.0, v1); Pages deploy live; PyPI publish pending credentials |

## Published

- Repo: https://github.com/creova-gif/ironrule (main + v0.1.0 + v1)
- Site: https://creova-gif.github.io/ironrule/ (GitHub Pages, `/site`)
- Action usable as `creova-gif/ironrule@v1`

## Remaining external steps

```bash
python3 -m build && twine upload dist/*   # PyPI (needs account)
```

Optional: point a custom domain at Pages and update canonical/og/sitemap
URLs in `site/` (currently the Pages URL).

## Honest limitations carried into release

- Structural diff is heuristic construct extraction, not tree-sitter.
- License keys are HMAC obfuscation-grade (THREAT_MODEL documents this;
  Ed25519 + shipped pubkey is the roadmap).
- `ee/drift.py` / `ee/evidence.py` are minimal helpers, not a monitoring
  platform — the /ee wedge is licensing + vertical packs today.
