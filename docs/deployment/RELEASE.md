# RELEASE — ironrule

Publish runbook. Everything below requires credentials/remotes that live
outside this repo — see RELEASE_READINESS.md for what is currently
blocked.

## 1. Remote — done

`origin` → https://github.com/creova-gif/ironrule (main, v0.1.0, v1
pushed). The action is usable as `creova-gif/ironrule@v1`; re-point `v1`
at each stable release:

```bash
git tag -f v1 && git push origin v1 --force
```

List in the GitHub Marketplace from the repo's Actions page.

## 3. PyPI

```bash
python3 -m build
twine check dist/*
twine upload dist/*
```

Core is stdlib-only — the wheel has no dependency pins to review.
Optional extras already declared: `dev` (pytest/ruff/mypy).

## 4. Site hosting

`site/` is fully static, live on GitHub Pages at
https://creova-gif.github.io/ironrule/ (main `/site`). To move to a
custom domain, add a CNAME in Pages settings and update the canonical /
og / sitemap URLs currently pointing at the Pages URL. Verify `og.png`
resolves publicly (1200×630) after any move.

## 5. Version policy

- `v0.1.0` — current: complete CLI surface (verify/gates/patch/baselines/
  exports/packs/license/init/doctor/diff), 185 tests.
- Cut `v0.2.0` when tree-sitter or Ed25519 keys land (documented honest
  limits); `v1.0.0` when the spec API is frozen.
- Every release: CHANGELOG section + retag + this runbook.

## 6. Post-deploy verification

```bash
pip install ironrule && ironrule doctor && ironrule init --workflow && ironrule verify .
```

in a clean environment is the acceptance check.
