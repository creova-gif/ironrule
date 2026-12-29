# DESIGN_SYSTEM_AUDIT — ironrule

Source of truth: Paper file `ironrule — Brand Identity & Product Kit`
(fileId 01MATE29Q7K1P820F7DYS42FG2). 92 design tokens, 6 pages,
15 boards, 5 reusable components.

## Brand system (built)

- Direction: industrial — concrete `#E8E7E1`, iron `#1A1917`, gate orange
  `#E8510F`, hazard `#F5B800`, verdict set (pass/block/info), forge darks.
- Type: Barlow Condensed (display), Inter (UI), JetBrains Mono (rules/CLI),
  Archivo Black (poster, reserved).
- Signature graphics: GateMark (rail + arm), verdict stamps, hazard stripe.
- Components: GateMark, LogoLockup, VerdictStamp, Button (incl. inverse),
  RuleRow.

## Boards

| Page | Boards |
|---|---|
| 00 Cover & Index | cover |
| 01 Brand System | logo, color, typography, elements/stamps/icons |
| 02 Component Library | buttons, stamps, table, inputs, nav, states |
| 03 Product Screens | gate run report, rules editor, rulepacks, mobile |
| 04 Marketing & Social | landing hero, OG/social, campaigns, print |
| 05 Motion & Guidelines | gate-drop keyframes, timing, easings |

## Gaps (audited)

- **No implemented surface** — the kit designs a landing hero (04a) but no
  marketing site exists in code. → building `site/` implementing the kit.
- Docs-site screens, dashboard views (evidence explorer), modals/dropdowns/
  charts remain unbuilt in Paper — acceptable for a CLI-first product
  (no app surface yet); revisit if a console ships.
- `--font-poster` (Archivo Black) reserved but unused in any board yet.

## Implementation contract

`site/` must consume the Paper tokens verbatim: the palette values above,
Barlow Condensed + Inter + JetBrains Mono via Google Fonts, verdict stamps
as CSS (rotated bordered label), hazard stripe as repeating-linear-gradient,
GateMark as inline SVG. No invented second design language.
