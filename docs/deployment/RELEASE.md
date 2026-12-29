# RELEASE — ironrule

Publish runbook. Everything below requires credentials/remotes that live
outside this repo — see RELEASE_READINESS.md for what is currently
blocked.

## 1. Remote

```bash
git remote add origin <url>
git push -u origin main --tags   # pushes v0.1.0
```

Site links assume `github.com/justinmafie/ironrule` — update `site/`,
`action.yml` examples, and `README.md` if the remote lands elsewhere.

## 2. Floating action tag

The composite action is referenced as `justinmafie/ironrule@v1`:

```bash
git tag -f v1 && git push origin v1 --force
```

Re-point `v1` at each stable release. List in the GitHub Marketplace
from the repo's Actions page once pushed.

## 3. PyPI

```bash
python3 -m build
twine check dist/*
twine upload dist/*
```

Core is stdlib-only — the wheel has no dependency pins to review.
Optional extras already declared: `dev` (pytest/ruff/mypy).

## 4. Site hosting

`site/` is fully static — serve as-is from GitHub Pages (Settings →
Pages → `/site` or a `gh-pages` worktree), Netlify, or Vercel. After
deploy:

- Replace `https://ironrule.dev` in `index.html` (canonical, og:url,
  og:image, twitter:image), `robots.txt`, `sitemap.xml`, `llms.txt`,
  `pricing.md` with the real domain — or confirm `ironrule.dev`.
- Verify `og.png` resolves publicly (1200×630).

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
