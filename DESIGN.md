# CampusOS Design System — DESIGN.md

**Repo:** LAN-based Student Information System (CampusOS)
**Branch:** `design/alphabet-design-system` (isolated dev branch — never merged to `main`, never force-pushed)
**Status:** Stage 1 of the 9-repo DESIGN.md restyling queue

---

## 1. Purpose & Scope

This document defines the CampusOS visual design system: semantic color tokens, typography scale, spacing, border radius, elevation, and the restyled shared layout, navigation, cards, buttons, and inputs.

It is a **design specification and implementation map** for the frontend (`assets/site.css`, `templates/index.html`, `app.ts`). It does **not** change the Django API, database schema, business logic, authorization model, or student data handling. All existing tests, offline/LAN operation, and student data safety invariants are preserved.

This design system is **explicitly inspired by Alphabet / Google Material Design** (token naming, elevation, surface layering, and a clamped typographic scale). It is **not** an Alphabet or Google product, it does not use any Alphabet/Google logo, wordmark, trademark, or brand asset, and it preserves CampusOS's own brand identity (the "Student System" bookmark/svg mark and name). CampusOS remains an offline-first, LAN-only student information system.

---

## 2. Design Principles (Material-inspired)

| Principle | What it means for CampusOS |
|---|---|
| **Material as metaphor** | Surfaces (paper/card) rest on a background; elevation communicates depth and hierarchy using shadows, not borders alone. |
| **Bold, graphic, intentional** | Semantic color tokens carry meaning (action, ink, line, error) so a glance conveys state. |
| **Motion provides meaning** | State changes (focus, hover, pressed, disabled) are communicated through opacity, brightness, and outline transitions. |
| **Adaptive, offline-first UI** | Single CSS file, no web fonts, no external requests, works at 320–1440+ px and in dark mode; the LAN app keeps working when the network drops. |
| **Accessibility first** | 44 px minimum touch targets, 3 px focus-visible outline, `prefers-color-scheme` dark mode, axe-clean, print-friendly. |
| **CampusOS brand first** | Colors, scale, and components are scoped to CampusOS. No Google/Alphabet names, logos, or trademarks appear anywhere. |

---

## 3. Brand Identity (CampusOS — own brand, preserved)

CampusOS keeps its existing brand mark: the inline SVG in `templates/index.html` header (rounded-square book icon + "Student System" wordmark) and its `book.svg` favicon. The design system applies **around** that brand; it does not replace, recolor to match, or imitate any third-party brand. Every token below is a CampusOS-owned semantic token.

> **Trademark notice:** No Alphabet Inc., Google LLC, Material Design logo, "Google" wordmark, "G" logo, Android, Chrome, or Chromium brand asset is copied, embedded, or referenced as a brand. "Inspired by Alphabet / Google Material Design" describes the design language origin only.

---

## 4. Semantic Color Tokens

All colors are defined as CSS custom properties on `:root` and overridden under `@media (prefers-color-scheme: dark)`. Tokens are semantic, not brand-named.

| Token | Role | Light value | Dark value |
|---|---|---|---|
| `--color-bg` | Page background | `#f2f6f5` | `#102024` |
| `--color-paper` | Card/surface base | `#ffffff` | `#1c2c30` |
| `--color-ink` | Primary body text | `#142c30` | `#eef8f5` |
| `--color-sub` | Secondary / muted text | `#52666c` | `#bccdc9` |
| `--color-line` | Hairline borders / dividers | `#d4dfdf` | `#374d4b` |
| `--color-action` | Primary button / brand accent | `#155e53` | `#97e3c7` |
| `--color-on-action` | Text on primary action | `#ffffff` | `#103128` |
| `--color-error` | Error text / border | `#a52b19` | `#ffad99` |
| `--color-focus` | Keyboard focus ring | `#4285e6` | `#4285e6` |
| `--color-shadow` | Elevation shadow color | `#142c30` (low alpha) | `#000000` (low alpha) |

Usage rules:
- `--color-action` is the single primary accent, applied to primary buttons and the active nav state only.
- `--color-error` is reserved for error states and validation alerts; never used for decorative text.
- `--color-sub` is used for captions, hints, and labels; never for primary headings.
- All component colors derive from these tokens via `var()`; no hardcoded hex appears in component rules.

---

## 5. Typography Scale

A single clamped, modular scale. All sizes derive from a 16 px base with a 1.5 line height. `system-ui` sans-serif stack (system fonts, no web fonts — offline-safe).

| Token | Selector / usage | Light | Dark |
|---|---|---|---|
| `--type-base` | Root font | `16px/1.5 system-ui, sans-serif` | same |
| `--type-brand` | `.brand` | `19px`, `750`, `letter-spacing -0.6px` | same |
| `--type-h1` | Page `h1` | `clamp(28px, 4vw, 40px)`, `1.2`, `-0.04em` | same |
| `--type-h2` | Panel `h2` | `19px`, `-0.02em` | same |
| `--type-label` | `label`, `small` | `14px`, `600/650` | same |
| `--type-control` | `input`, `button`, `select` | `16px` (inherit) | same |

Rules:
- Headings use `letter-spacing` negative tracking for display sizes only; body text uses default tracking.
- `font-variant-numeric: tabular-nums` is set globally so numbers align in tables/rows.
- All text inherits `color: var(--color-ink)` unless explicitly muted (`--color-sub`).

---

## 6. Spacing & Layout

| Token | Value | Usage |
|---|---|---|
| `--space-xs` | `6px` | label gaps, control inline gaps |
| `--space-sm` | `12px` | header gap, row gaps |
| `--space-md` | `14px` | grid gap, section margins |
| `--space-lg` | `16px` | form + button margins, notice margins |
| `--space-xl` | `18px` | section margin-bottom, card padding vertical clamp floor |
| `--space-2xl` | `20px` | main horizontal padding |
| `--space-3xl` | `24px` | login panel padding clamp floor |
| `--space-4xl` | `28px` | card padding clamp ceiling |
| `--space-5xl` | `64px` | main margin clamp ceiling |
| `--container-max` | `1140px` | main content max-width |
| `--login-max` | `940px` | login shell max-width |

Layout rules:
- `main` is centered at `max-width: var(--container-max)` with `margin: clamp(22px, 5vw, var(--space-5xl)) auto` and `padding: 0 var(--space-2xl)`.
- Header uses `padding: 14px max(5vw, calc(50% - 550px))` for responsive side gutters.
- Grid uses `repeat(auto-fit, minmax(min(100%, 290px), 1fr))` with `gap: var(--space-md)`.
- All spacing values are referenced via `var(--space-*)`; no magic numbers in component spacing.

---

## 7. Border Radius & Elevation

| Token | Value | Usage |
|---|---|---|
| `--radius-sm` | `9px` | inputs, buttons, select |
| `--radius-md` | `18px` | section cards, article panels |
| `--radius-lg` | `50%` | decorative art circles (login art only) |

Elevation tokens (box-shadow), applied as `--elevation-1` … `--elevation-3`:

| Token | Value | Usage |
|---|---|---|
| `--elevation-1` | `0 3px 6px #142c3004` | section / card default |
| `--elevation-2` | `0 8px 24px #18393910` | raised card / modal-like panels |
| `--elevation-3` | `0 20px 60px #18393910` | login shell (highest surface) |

Rules:
- Elevation increases with surface importance; cards use `--elevation-1`, login uses `--elevation-3`.
- Dark mode shadows are not strengthened (shadows are already subtle); only surface colors invert.
- `border-radius` is applied consistently: `--radius-sm` for controls, `--radius-md` for surfaces.

---

## 8. Components

### 8.1 Shared layout
- `header`: flex row, `justify-content: space-between`, paper background, 1px line border-bottom, sticky feel at top.
- `.brand`: inline-flex with the CampusOS bookmark SVG + wordmark; preserves brand identity.
- `nav`: flex row to the right of brand; primary actions only.
- `main`: centered container, `tabindex="-1"` for skip-to-content focus.
- `.skip`: focus-visible skip link to `#content`.

### 8.2 Navigation
- Text buttons in `nav`, no icon-only nav.
- Primary action buttons use `--color-action` / `--color-on-action`; secondary use `--color-bg` background with `--color-action` text.
- Focus ring `3px solid var(--color-focus)`, `outline-offset: 3px`.

### 8.3 Cards & surfaces
- `section`, `article`: `--color-paper` background, 1px `--color-line` border, `--radius-md`, `--elevation-1`, clamp padding `16px–28px`, `margin-bottom var(--space-xl)`.
- `.grid article`: margin `0` (grid gutters provide separation).
- `.login`: highest-elevation surface `--elevation-3`, grid split into art + form, brand art keeps CampusOS colors.

### 8.4 Buttons
- Base: `font-weight 650`, `min-height 44px`, `--radius-sm`, border `1px solid transparent`, `padding: 9px 13px`, `font: inherit`, `background: var(--color-action)`, `color: var(--color-on-action)`, `cursor: pointer`.
- `:hover`: `filter: brightness(1.14)` (light) / subtle lift (dark).
- `:disabled`: `opacity 0.65`, `cursor: wait`.
- `.secondary`, `nav button`: background `--color-bg`, color `--color-action`, border-color transparent.
- `form + button`: top margin `var(--space-lg)`.

### 8.5 Inputs
- `input`, `select`: width `100%`, color `--color-ink`, background `--color-paper`, border `1px solid var(--color-sub)`, `--radius-sm`, `min-height 44px`, `padding: 9px 13px`, `font: inherit`.
- `label`: `display: grid`, gap `var(--space-xs)`, `font-weight 600`, `color: var(--color-sub)`.
- `*:focus-visible`: outline `3px solid var(--color-focus)`, offset `3px`.
- `.register > label`: vertical spacing `18px 0`.
- `.choices > div`: flex gap `var(--space-xs)`, wrap.

### 8.6 Status & feedback
- `#notice`, `#error`: paper background, left 4px accent border, padding `14px`, margin-bottom `var(--space-lg)`.
- `#error` uses `--color-error`; `#notice` uses `--color-action`.

---

## 9. Accessibility, Offline/LAN, Data Safety & Compliance

### 9.1 Accessibility (preserved & extended)
- Minimum touch target `44px` on all buttons and inputs.
- `*:focus-visible` 3px outline ring for keyboard navigation.
- Skip-to-content link and `tabindex="-1"` on `#content`.
- `aria-label` on every input; `aria-describedby` links row actions to admission/name identity (preserved from `app.ts`).
- `prefers-color-scheme: dark` full token inversion.
- Print media: hides header/buttons/notices, forces black-on-white, avoids breaking rows.
- Axe-core run in browser tests must report zero violations (unchanged).

### 9.2 Offline / LAN operation (unchanged)
- Single `assets/site.css` + `assets/app.js`; no web fonts, no external stylesheets, no CDN, no third-party frontend requests.
- BroadcastChannel `sis` tab sync and `online`/`offline` notices preserved.
- CSRF token read from the same-page cookie; all API calls relative to `/api/v1/` on the LAN host.
- `window.print()` report path preserved; print media restyled but content-complete.

### 9.3 Student data safety (unchanged)
- No student records, PII, or credentials leave the LAN. No third-party integrations, native apps, or deployment authorized.
- Django CSRF, Argon2id password hashing, strict session expiry, rate limiting, audit append-only guard, and optimistic concurrency (version) checks all preserved.
- This design change touches only presentational CSS/HTML/TS; no schema, authorization, or data-flow change.

### 9.4 Compliance with this task
- Strictly ₹0 / $0 additional cost: no new dependencies, services, or assets purchased.
- Branch `design/alphabet-design-system` is isolated; never merged to `main`, never force-pushed.
- All existing tests (pytest, Playwright, axe, TypeScript, Django, ruff, mypy, prettier) run unchanged with zero regressions and no weakened assertions.

---

## Implementation map (token → CSS)

| DESIGN.md token | `assets/site.css` custom property |
|---|---|
| `--color-bg` | `--bg` |
| `--color-paper` | `--paper` |
| `--color-ink` | `--ink` |
| `--color-sub` | `--sub` |
| `--color-line` | `--line` |
| `--color-action` | `--action` |
| `--color-on-action` | `--on` |
| `--color-error` | `--error` |
| `--color-focus` | focus outline `#4285e6` (kept) |
| `--type-base` | `font: 16px/1.5 system-ui, sans-serif` on `:root` |
| `--type-brand` | `.brand` font shorthand |
| `--type-h1` / `--type-h2` | `h1` / `h2` rules |
| `--space-*` | inline clamp/px values (mapped in Stage 2) |
| `--radius-sm` / `--radius-md` | `border-radius` on inputs/buttons and sections/articles |
| `--elevation-1` … `--elevation-3` | `box-shadow` on section/article/login |

---

**End of DESIGN.md.** Companion implementation: Stage 2 maps these tokens into `assets/site.css` variables; Stage 3 restyles components; Stage 4 verifies; Stage 5 commits on `design/alphabet-design-system`.
