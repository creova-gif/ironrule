# DESIGN — ironrule

Incumbent visual system, recorded from `site/` (first implementation of
the Paper kit `ironrule — Brand Identity & Product Kit`,
fileId `01MATE29Q7K1P820F7DYS42FG2` — that file remains the source of
truth for expansion).

## World

Industrial. Concrete × safety orange. The mood is a factory gate: flat
surfaces, hard edges, verdict stamps, hazard stripes. Forge dark
`#161513` is the hero/poster register; white and concrete `#E8E7E1`
alternate for reading sections. One accent: gate orange `#E8510F`,
deepened to `#B43D08` on hover.

## Tokens

`site/styles.css :root` carries the Paper token set verbatim — colors,
three families (Barlow Condensed display, Inter UI, JetBrains Mono for
code/labels/data), 4px spacing scale, breakpoints 390/768/1440, radii
2–20px. Change tokens in Paper first, then sync.

## Components shipped

- **GateMark** — orange rounded square, angled barrier arm, post, two
  dots. Inline SVG; favicon at `site/gatemark.svg`.
- **VerdictStamp** — 3px bordered mono label, rotate(-3deg). Enters with
  a one-time "slam" (scale 1.7→1) via IntersectionObserver; the only
  authored motion on the page. Reduced-motion disables it.
- **Chips** — verdict pills: block `#C22E1F`, pass `#1D7A4D`,
  warn `#F5B800` (iron text), skip mute.
- **Terminal** — forge-raise panel, dot chrome, mono body, footer meta,
  hazard-stripe bottom edge (repeating-linear-gradient -45deg
  gate/iron).
- **Panel/table** — concrete header band, hairline row separators,
  hairline-bordered stat blocks; blocked stat gets a 2px block-red
  border.
- **Buttons** — mono uppercase: gate (orange) primary, white secondary
  on dark; `scale(0.98)` press, color-only hover.

## Rules

- Headlines: Barlow Condensed uppercase, `clamp()` display sizes,
  single-line at desktop where the kit shows it.
- Mono is for code, data, and labels — never a decorative costume.
- No gradients/glows/blur decoration, no emoji or glyph icons, no
  generic card grids — sections vary surface (forge/white/concrete)
  and structure instead.
- Terminal previews show real CLI output, not mock text.
- Section heads left-aligned; body measure ≤64ch; FAQ/quiet content
  caps at 768px.
- One accent per surface; the hazard stripe appears only under the
  hero terminal and nowhere else.
