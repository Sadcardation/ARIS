# paper-poster-html — Final Converged Design

Date: 2026-06-05. Status: Converged implementation specification (reviewed across 3 external Codex rounds).

## 0. Positioning

- HTML+CSS is the default poster pipeline; legacy `/paper-poster` (LaTeX `tcbposter`) is deprecated as a redirect stub.
- Core measurement/render scripts from `posterly` (MIT, `github.com/Chenruishuo/posterly`) are vendored inside the skill (`LICENSES/posterly-MIT.txt` + `NOTICE.md`).

## 1. Directory Layout

```text
skills/paper-poster-html/
├── SKILL.md
├── LICENSES/posterly-MIT.txt
├── NOTICE.md
├── templates/
│   ├── README.md
│   ├── COMPONENTS.md          # Component contract catalog
│   ├── landscape_4col.html    # Forked from posterly, de-gradient + tokenized
│   ├── landscape_hero.html
│   ├── portrait_2col.html
│   └── tokens/
│       ├── generic.json       # Default: slate-blue #2D5F8B + gold #C9A24A
│       ├── iclr.json ... cvpr.json   # Opt-in venue packs
└── scripts/
    ├── poster_check.py        # Vendored (measure/preflight/polish/verify-final)
    ├── render_preview.py      # Vendored (Playwright print render)
    ├── _posterly/...          # Vendored internal modules
    ├── style_check.py         # Style hard gate (12 rules)
    ├── asset_check.py         # Real paper-figure provenance gate
    ├── run_gates.py           # Runs all gates in canonical order, writes GATE_REPORT.json
    ├── extract_pdf_figures.py # PDF -> contact sheet -> candidate crops
    └── preprocess_figures.py  # Autocrop / format conversion / resolution check
```

Working directory output:
```text
poster_html/
├── poster.html / poster.pdf / poster_preview.png
├── POSTER_STATE.json / GATE_REPORT.json
├── CLAIM_EVIDENCE.md / FIGURE_MANIFEST.json
└── assets/{paper_figures,logos,qr,mathjax}/
```

## 2. Design Token Discipline

- **Default palette = `generic` (all venues)**: accent `#2D5F8B` family + gold `#C9A24A` family + neutrals. Venue palettes are opt-in (`— venue-colors: true`) constrained to accent S <= 0.55, L in [0.25, 0.45]; gold H in [38, 48], S <= 0.65, L in [0.42, 0.65]; **no purple primary accent** (H 250-285) unless `— allow-purple: true`. Venue identity defaults to a text badge.
- Font sizes must use the `--fs-*` token scale (<= 9 steps; exceeding warns).
- Serif body (Charter / Source Serif Pro / Georgia / Times New Roman) + sans headings (Inter / Aptos / Helvetica Neue / Arial); mono for code only (Menlo / Consolas).

## 3. `style_check.py` Source Gate Rules

| # | Severity | Rule |
|---|----------|------|
| 1 | HARD | Color literals allowed only in token files / `:root` token block (exempt: inline SVG with `data-color-exempt="logo"`). |
| 2 | HARD | No inline `style` attributes for color/font/size/layout (exempt: logo SVGs and `style="width: NN%"` on `data-source="paper"` `<img>`). |
| 3 | HARD | Component CSS colors must use `var(--...)`. |
| 4 | HARD | Rendered non-neutral hue clusters <= 2 (18 deg radius, within accent/gold hue +/- 22 deg; non-neutral = alpha >= 0.10 and S >= 0.18; exempt: `<img>`, logo, `data-source="paper"`, QR). |
| 5 | HARD | No `linear-gradient`; `radial-gradient` allowed only on `.poster` background with all stops alpha <= 0.06. |
| 6 | HARD | Font pairing: serif stack for body, sans stack for headings/table headers. |
| 7 | HARD | Font allowlist (§2). |
| 8 | HARD | Font sizes must use `--fs-*` tokens or component classes; no arbitrary `px` drift. |
| 9 | WARN | More than 9 font-size token steps. |
| 10 | HARD | Contract attributes: paper figures require `data-source="paper"` + `data-asset-id`; logo exemptions must be explicit. |
| 11 | HARD | No ad-hoc decorative SVGs; inline SVG allowed only for logo, QR fallback, or registered `COMPONENTS.md` diagrams. |
| 12 | WARN | Large dark blocks (L < 0.18 covering > 8% of poster area). |

## 4. `asset_check.py` Paper-Figure Gate

- At least 2 `data-source="paper"` figures; each >= 1.5% of poster area; total paper-figure area >= 12% of body (waivable for pure-theory papers).
- Natural raster dimensions >= 1.5x rendered size (target 2x).
- `FIGURE_MANIFEST.json` requires source PDF hash, page, bbox, crop DPI, asset SHA-256, and `from_paper`.
- Extraction chain: paper source `figures/` (prefer vector SVG/PDF -> SVG) -> PDF-only PyMuPDF 300-450 DPI contact sheet -> candidate crop + user bbox -> hard fail if < 2 figures without explicit human waiver.

## 5. Equation Gate

- `EQN/BROKEN` (MathJax failed to render): HARD.
- `EQN/UNDERSIZED`: `.eqn` inner box > 80px tall with math bbox < 15% area -> HARD; < 25% or bottom whitespace > 35% -> WARN (must fix or waive before final).

## 6. Local MathJax

Phase 0 downloads `tex-svg.js` into `poster_html/assets/mathjax/` (cached) and references it locally; CDN is draft-only after user approval, and final measure gate remains HARD on MathJax failure.

## 7. `run_gates.py` + `GATE_REPORT.json`

- Canonical order: `preflight -> style_check -> asset_check -> measure -> polish`.
- Accumulates all failures by default (`--fail-fast` optional).
- `polish` WARNs must be cleared or explicitly waived before Phase 6.

## 8. Workflow Phases

| Phase | Scope | Gate | Checkpoint |
|---|---|---|---|
| 0 | Resume + deps (Playwright chain) + official venue spec lookup (URL + date stored in state) | -- | Confirm venue/canvas |
| 0.5 | Design questionnaire (layout/palette/logo/QR/source) | -- | Confirm design inputs |
| 1 | Paper ingest + content plan + claim->evidence table | External fresh reviewer content audit | All claims grounded or accepted tradeoff |
| 2 | Figure extraction & preprocessing | `asset_check` + `FIGURE_MANIFEST` | Manual crop review if PDF-only |
| 3 | Scaffold + token patch | `preflight` + `style_check` | -- |
| 4 | Layout hard loop | `preflight` + `style` + `asset` + `measure` (spread < 5, aim < 3; footer gap 30-50; intercard 12-50; fill 95-101%; position <= 2px) | -- |
| 5 | Render + visual rubric review (§9) | <= 3 issues x <= 3 rounds; fixes restricted to §10 vocabulary | -- |
| 6 | Final external reviewer audit (fresh thread inspecting final HTML + PDF, read-only) | Any fix loops back to Phase 4/5 | -- |
| 7 | `verify-final` + report | Single-page PDF, exact dimensions, <= 20MB, no TODO, no remote assets | Done |

Playwright fallback chain: bundled Chromium -> `python -m playwright install chromium` -> `channel="chrome"` -> if still unavailable, output content plan/scaffold marked "not print verified" and do not emit a final PDF.

## 9. Visual Rubric (Phase 5)

Score 1-10 with critical caps: missing/<2 real paper figures -> <= 3; broken canvas/clipping/unreadable equations -> <= 4; >= 4 hue families or heavy gradient header -> <= 4; large empty card/column -> <= 5; fabricated visual claim -> <= 3.
Output format: `SCORE: N/10`, `CAPS_TRIGGERED`, `TOP_ISSUES (<= 3)`, `ALLOWED_FIX_TYPE: token|component|rebalance|asset|template/canvas`, `PATCH_LOOP_RISK`.

## 10. Allowed Fix Vocabulary

Inside the visual review loop, only these edits are allowed:
(a) `:root` token value updates;
(b) swapping/adding/removing registered `COMPONENTS.md` component instances;
(c) content rebalancing across columns / paper-grounded copy edits / figure sizing within AR bounds;
(d) canvas or template switch;
(e) global component stylesheet adjustments using tokens only (no raw hex);
(f) switching predefined variants (`.figure--wide`, `.card--compact`, `.eqn--large`, `.nowrap`) registered in `COMPONENTS.md`;
(g) asset fixes (re-crop / higher-res source figure / re-preprocess).
Forbidden: inline styles, raw hex colors, ad-hoc decorative SVGs, single-element font-size overrides, or inventing new components inside the loop.

## 11. `COMPONENTS.md` Contract

Each component documents purpose, allowed variants, required data attributes, token usage, inspecting gates, allowed fix operations, and anti-patterns. Initial set: `card`, `numbered-card`, `figure-card`, `hero-figure`, `eqn`, `result-table`, `claim-evidence`, `keybox`, `takeaways`, `qr-block`, `venue-badge`, `footer`.

## 12. Defenses Against Known Failure Modes

- Remote asset `networkidle` hang -> localize assets.
- Color smuggling via logo exemption -> explicit `data-color-exempt="logo"`.
- Low-res crops -> 1.5x / 2x natural-resolution check.
- Bloated raster PDFs -> 20MB limit in `verify-final`.
- Visual loop inventing ad-hoc styles -> §10 fix vocabulary.
- Stale venue dimensions -> live lookup with URL + date in state.
- Copy edits introducing ungrounded claims -> Phase 6 audits final HTML/PDF directly.

## 13. Acceptance Case

Validated on a public ICLR 2026 paper (185 x 90 cm landscape canvas, generic palette, figures extracted from PDF): all gates PASS, column spread < 1 px, cross-model final audit PRINT-READY.
