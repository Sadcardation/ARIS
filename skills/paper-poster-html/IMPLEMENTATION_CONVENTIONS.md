# paper-poster-html Implementation Conventions

Companion to `DESIGN_FINAL.md`. Defines cross-file contracts that templates, token files, and gate scripts must follow verbatim.

## A. CSS Token Contract (shared by `templates/`, `tokens/*.json`, and `style_check.py`)

The `:root` token block MUST be wrapped by `/* ===== DESIGN TOKENS ===== */` and `/* ===== END DESIGN TOKENS ===== */` (`style_check.py` locates the token block using these markers).

Color tokens (the only place raw color literals are permitted):
```css
--accent: #2D5F8B;  --accent-deep: #1F4566;  --accent-light: #E8F1F8;  --accent-soft: #D7E5F0;
--gold: #C9A24A;    --gold-soft: #FFF7E0;
--text-primary: #1A1A1A;  --text-secondary: #555555;  --text-muted: #888888;
--bg-page: #F6F2F0;  --bg-card: #FFFFFF;  --bg-card-tint: #FAFAFB;  --bg-emphasis: var(--accent-light);
--border-soft: #D8D8D8;  --border-strong: var(--accent);
```

Font-size scale (9 steps; all template `font-size` values must reference one of these; `calc(var(--fs-N) * k)` is allowed only for predefined `COMPONENTS.md` variants):
```css
--fs-1: calc(9 * var(--u));   /* micro label */   --fs-2: calc(10 * var(--u));  /* small caption */
--fs-3: calc(11 * var(--u));  /* caption/table */ --fs-4: calc(12 * var(--u));  /* body */
--fs-5: calc(13 * var(--u));  /* eqn/emphasis */  --fs-6: calc(15 * var(--u));  /* subheading */
--fs-7: calc(16 * var(--u));  /* section title */ --fs-8: calc(22 * var(--u));  /* banner metric */
--fs-9: calc(32 * var(--u));  /* main title */
```

Units: `--u: 1.6px` (screen) / `@media print { :root { --u: 1mm } }`. All other dimensions use `calc(N * var(--u))`; hairlines may use raw `px` (<= 2px).

## B. HTML Attribute Contract

| Attribute | Purpose | Checked By |
|---|---|---|
| `data-measure-role="poster|header|banner|body|column|card|hero|footer-strip|footer"` | Vendored layout measurement anchors (do not alter) | `poster_check` measure |
| `data-source="paper"` + `data-asset-id="<manifest id>"` | Marks figures extracted from the paper | `asset_check` + `style_check` exemption |
| `data-color-exempt="logo"` | Color exemption for logo/seal SVGs | `style_check` |
| `data-fig-layout="beside-text"` | Side-by-side figure/text AR opt-out (vendored) | `poster_check` polish |

Inline `style=` attributes are forbidden across templates and final posters (Rule 2), except inside `data-color-exempt="logo"` SVG markup and `style="width: NN%"` on `data-source="paper"` `<img>` tags. Use template utility classes instead:
```css
.fs-1 ... .fs-9        /* font-size: var(--fs-N) */
.mt-1 ... .mt-6        /* margin-top: calc(N * var(--u)) */
.mb-1 ... .mb-4        /* margin-bottom */
.w-45 .w-50 ... .w-100 /* figure width 45%..100% in 5% steps */
.text-secondary .text-muted .nowrap .text-center
```

## C. CLI Contract (`scripts/`)

All scripts target Python 3.10+ using stdlib plus lazy-imported PyMuPDF (`fitz`) / PIL / Playwright (with clear error + fallback guidance if missing). Exit codes: `0` = pass, `1` = hard fail, `2` = usage/environment error.

### `style_check.py`
```text
python3 style_check.py POSTER.html [--tokens TOKENS.json] [--json OUT.json]
                       [--no-render]  # skip rendered gates (Rules 4 and 12 marked SKIPPED)
```
Implements the 12 rules in `DESIGN_FINAL.md` §3. Static source rules (1-3, 5-11) parse HTML/CSS directly; rendered rules (4, 12) inspect computed styles via Playwright. Hue clustering converts `rgba` to HSL, filters non-neutrals (alpha >= 0.10, S >= 0.18), clusters greedily at 18 deg radius, and requires <= 2 clusters centered within +/- 22 deg of token accent/gold hues.
JSON output: `{"gate":"style","status":"PASS|FAIL|WARN","rules":[{"id":1,"severity":"hard","status":"PASS","detail":"..."}]}`.

### `asset_check.py`
```text
python3 asset_check.py POSTER.html --manifest FIGURE_MANIFEST.json [--json OUT.json]
                       [--min-paper-figs 2] [--min-fig-area 0.015] [--min-total-area 0.12]
                       [--waive-total-area]   # pure-theory paper waiver
                       [--no-render]          # approximate area from natural sizes
```
Verifies >= N `data-source="paper"` figures with `from_paper=true` in manifest, each >= 1.5% poster area, total >= 12% body area (waivable), natural resolution >= 1.5x rendered (WARN < 2x), required manifest fields present, and matching SHA-256 checksums.

### `run_gates.py`
```text
python3 run_gates.py POSTER.html [--report GATE_REPORT.json] [--fail-fast]
                     [--strict-polish] [--tokens TOKENS.json] [--manifest FIGURE_MANIFEST.json]
                     [--waive-total-area] [--no-render]
```
Runs gates in canonical order (`preflight -> style -> asset -> measure -> polish`), accumulating failures by default, invoking sibling scripts via `sys.executable`, and writing `GATE_REPORT.json` per `DESIGN_FINAL.md` §7.

### `extract_pdf_figures.py`
```text
python3 extract_pdf_figures.py PAPER.pdf --out DIR [--dpi 350]
        contact-sheet                      # full-page thumbnails + candidate bounding boxes
        crop --page P --bbox x0,y0,x1,y1 --name ID [--caption-hint "..."]
        auto                               # auto-detect large figure/table regions
```
`bbox` coordinates are in PDF points (72 DPI, PyMuPDF default). `crop` renders the region at `--dpi`, saves PNG to `DIR`, and upserts `FIGURE_MANIFEST.json`. `contact-sheet` writes `DIR/contact_sheet_pNN.png`.

### `preprocess_figures.py`
```text
python3 preprocess_figures.py IMG... [--autocrop] [--pad 6] [--min-px 1200 700] [--manifest M.json]
```
Autocrops white margins using `ImageChops.difference` with `--pad` pixels preserved, checks minimum resolution, and updates `natural_px` / `sha256` in the manifest.

## D. `FIGURE_MANIFEST.json` Schema

```json
{
  "schema_version": 1,
  "source_pdf": {"path": "...", "sha256": "..."},
  "figures": [
    {"asset_id": "fig_method", "file": "assets/paper_figures/fig_method.png",
     "from_paper": true, "page": 3, "bbox": [72.0, 100.0, 520.0, 380.0], "dpi": 350,
     "sha256": "...", "natural_px": [2178, 1362], "caption_hint": "Figure 2: ..."}
  ]
}
```

## E. Template Adaptation Recipe (`posterly` -> ARIS Fork)

Applied to all 3 HTML templates:
1. Header comment preserving upstream attribution (`posterly`, MIT) and noting ARIS modifications.
2. Remove gradients from top bar (`.poster::before`), banners, and gold callouts; retain subtle `.poster` radial tint (alpha <= 0.06).
3. Wrap `:root` tokens with `DESIGN TOKENS` markers and map all `font-size` rules to `--fs-1..9`.
4. Replace inline `style="..."` with utility classes (§B).
5. Document `data-source="paper"` + `data-asset-id` on figure slots and `data-color-exempt="logo"` on logo slots.
6. Preserve all `data-measure-role` attributes.
7. Document `@page` + `.poster` canvas resize pairing (e.g., ICLR 2026 `185cm 90cm landscape`).
8. Provide `.eqn--large` (`font-size: calc(var(--fs-5) * 1.25)`).
9. Self-check: no `linear-gradient`, no raw `#hex` outside the token block/logo SVG, and no unexempt `style=`.

## F. `tokens/*.json` Schema

```json
{"name": "generic",
 "accent": {"base": "#2D5F8B", "deep": "#1F4566", "light": "#E8F1F8", "soft": "#D7E5F0"},
 "gold": {"base": "#C9A24A", "soft": "#FFF7E0"},
 "neutrals": {"text_primary": "#1A1A1A", "text_secondary": "#555555", "text_muted": "#888888",
              "bg_page": "#F6F2F0", "bg_card": "#FFFFFF", "bg_card_tint": "#FAFAFB",
              "border_soft": "#D8D8D8"},
 "hue_centers": {"accent": 210, "gold": 43}}
```
Venue pack rules: accent S <= 0.55, L in [0.25, 0.45], avoid H 250-285; gold stays fixed at generic values; derive `light`/`soft` from `base`.

## G. Test Baseline

Upstream `posterly/examples/hello_world/poster.html` passes the vendored layout gates (expected to fail `style_check` due to upstream inline styles). ARIS-adapted scaffold templates must pass static `style_check` cleanly before content population (expected to fail `measure` until filled).
