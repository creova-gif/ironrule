# Documentation index

Start here: [README](../README.md) for install + quickstart.

## Using ironrule

- [API/CLI reference](api/CLI.md) — every subcommand, flag, and exit code
- [THREAT_MODEL](THREAT_MODEL.md) — security assumptions, licensing limits
- `examples/` — GitHub PR gate, GitLab CI, pre-commit configs
- `action.yml` — composite GitHub Action inputs/outputs

## Developing ironrule

- [development/SETUP](development/SETUP.md) — env, layout, conventions,
  DSL gotchas
- [architecture/](architecture/) — system and moat architecture
- [adr/](adr/) — decision records (001 = open-core boundary)
- [evaluation/](evaluation/) — eval methodology (`evals/`, `benchmarks/`)
- CONTRIBUTING.md — workflow and standards

## Releasing

- [deployment/RELEASE](deployment/RELEASE.md) — publish runbook
  (remote, tags, PyPI, site hosting)
- [RELEASE_READINESS](../RELEASE_READINESS.md) — gate status + blocked
  externals

## Strategy & audit

- [strategy/moat_register.yaml](strategy/moat_register.yaml) + [MOAT](MOAT.md)
- [strategy/EARLY_TRACTION](strategy/EARLY_TRACTION.md) — ICP, channels,
  pilot plan
- [business/](business/) — unit economics · [legal/](legal/) — IP/licensing
- [roadmap/](roadmap/) — defensibility roadmap · [research/](research/)
- [PRODUCT_AUDIT](../PRODUCT_AUDIT.md) ·
  [PRODUCT_ARCHITECTURE](../PRODUCT_ARCHITECTURE.md) ·
  [DESIGN_SYSTEM_AUDIT](../DESIGN_SYSTEM_AUDIT.md) ·
  [PRODUCT_COMPLETION_TRACKER](../PRODUCT_COMPLETION_TRACKER.md)
