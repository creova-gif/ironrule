# EARLY_TRACTION — ironrule

Grounded in PROJECT_SPEC positioning and shipped capability only.
No invented customers, testimonials, or metrics — baselines are zero.

## Ideal customer profile

- **Primary**: platform/DevEx team at a company where AI writes or
  patches production code, with at least one written rulebook today
  (security policy, compliance checklist, style canon) that is enforced
  by humans reading diffs.
- **Secondary**: regulated engineering org (fintech, medtech, aerospace)
  that must produce audit evidence for software changes.
- **Anti-ICP**: teams wanting a linter, a SAST scanner, or a hosted
  policy SaaS — ironrule is none of those.

## Positioning sentence

"Your written rules compile into gates — AI writes the code, ironrule
proves conformance before it merges, fully local."

## Wedge use case

The pre-commit + PR gate for teams adopting AI coding agents:
`verify --staged` and `verify --baseline origin/main --diff` answer
"did this patch cross a rule?" in seconds, locally, with evidence.
Everything else (vertical packs, drift, evidence) extends from there.

## Channels (in order of expected yield)

1. **Show, don't tell** — the gate-run output IS the pitch. Short
   recordings: `init && verify` blocking a secrets regression.
2. **OSS distribution** — GitHub repo + PyPI + the composite action in
   Marketplace (publish after remote push).
3. **Direct outreach** — platform teams posting publicly about
   agent-governance pain; offer a 30-min rules-to-gate working session,
   not a sales deck.
4. **Content** — the "written rules, enforced" thesis; publish the
   dogfooding story (ironrule gates its own repo) as proof.
5. **Regulated verticals** — only after OSS traction proves the engine;
   sell rulepacks against named compliance needs.

## Pilot program

- Target: 3–5 teams, ~4 weeks each.
- Entry: `pip install ironrule && ironrule init` on their repo; we help
  encode 5–10 real rules from their actual rulebook.
- Success criteria: rules file in the repo, gate wired into pre-commit
  or CI, at least one real regression caught or explicitly zero in
  4 weeks (either is a publishable result — no vanity metrics).
- Exit interview feeds spec-coverage gaps into the compiler roadmap.

## Feedback collection

- Structured: `ironrule doctor` output + `verify --json` report shared
  voluntarily; spec-compile assumption notes are the product telemetry.
- Qualitative: weekly pilot sync; track which rule phrasings compile
  wrong (the DSL's sharpest edge).

## Activation & retention metrics

- Activation: time-to-first-gate (target <10 min from pip install).
- Engagement: rules per repo, gate runs per week, exports used.
- Retention: gates still wired after 4 weeks.
- Conversion: pilot → Team ($600/mo) when a vertical pack maps to a
  named compliance requirement; → Enterprise when evidence packs enter
  an audit workflow.
- Honest baseline: all metrics start at zero; first real numbers come
  from pilots, not projections.
