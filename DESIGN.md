# CampusOS UI Design System — Alphabet / Google full-website UI

**Repository:** LAN-based Student Information System (CampusOS)

**Branch:** `design/alphabet-full-website` (isolated; never merge to `main`, never force-push)

**Status:** Full staff-application visual redesign — Alphabet / Google Material 3 full-website UI

## 1. Purpose and boundaries

This document describes the shared visual system used by the CampusOS staff application. The visual language takes cues from Alphabet / Google Material 3: clear semantic color roles, a bounded typographic scale, tonal surfaces, purposeful elevation, responsive components and direct feedback. The interface uses only CampusOS identity and locally bundled assets; it does not display third-party marks, wordmarks or copied artwork.

This is a presentation-layer change. It preserves existing routes, API contracts, authorization, student-record isolation, audit behavior, offline/LAN operation and copy describing the workflows. No schema, data flow or runtime dependency was added. No paid asset, service or API is used.

## 2. CampusOS identity

The header keeps the existing inline book mark and `book.svg` favicon. The wordmark is **CampusOS**, with **Student System** as its descriptor. The login message and workflow copy remain intact. The footer identifies the staff-facing, school-network context without suggesting an internet service.

The top navigation bar carries the CampusOS book mark and wordmark on the left, opposite role-scoped navigation items. The current section carries both a visual selected state and `aria-current="page"`.

## 3. Google / Alphabet color roles

`assets/site.css` is the source of truth. Components use semantic Material 3 color roles rather than component-specific brand colors.

| Role | Light | Dark | Purpose |
|------|-------|------|---------|
| `--sys-color-background` | `#f1f3f4` | `#0b1013` | App canvas |
| `--sys-color-surface` | `#ffffff` | `#13181a` | Surface and controls |
| `--sys-color-surface-container` | `#e7e9ea` | `#1c2124` | Elevated tonal panels |
| `--sys-color-surface-container-high` | `#d7d9da` | `#2a2f32` | Higher-emphasis surfaces |
| `--sys-color-on-surface` | `#1a1d1e` | `#e6e8ea` | Primary text on surface |
| `--sys-color-on-surface-variant` | `#494d4f` | `#b4b7b9` | Supporting text |
| `--sys-color-outline` | `#b4b7b9` | `#494d4f` | Dividers and borders |
| `--sys-color-primary` | `#1f6f5b` | `#5ec9a6` | Primary action and emphasis |
| `--sys-color-primary-container` | `#e6f2ee` | `#133a30` | Selected and hover surfaces |
| `--sys-color-on-primary` | `#ffffff` | `#00241b` | Text on primary |
| `--sys-color-secondary` | `#4c6272` | `#9db0c1` | Secondary actions |
| `--sys-color-secondary-container` | `#e8edf1` | `#233341` | Secondary tonal surfaces |
| `--sys-color-tertiary` | `#6a5a7f` | `#c9a9e8` | Tertiary accents |
| `--sys-color-tertiary-container` | `#efe5f7` | `#34214c` | Tertiary tonal surfaces |
| `--sys-color-error` | `#b3261e` | `#ff8a74` | Errors and destructive actions |
| `--sys-color-error-container` | `#f9deda` | `#3d1b15` | Error tonal surfaces |
| `--sys-color-focus` | `#3576c8` | `#90bfff` | Visible keyboard focus |

Color roles follow Material 3 tonal relationships: containers provide accessible on-color contrast, and surfaces stack in discrete tonal steps so cards and sections read as layered paper.

## 4. Typography scale

Type uses the local system sans-serif stack; no web fonts are requested. The scale is bounded to Alphabet / Google editorial proportions:

| Scale | Size | Line-height | Weight | Use |
|-------|------|-------------|--------|-----|
| `--sys-type-display-large` | clamp(40px, 6vw, 56px) | 1.10 | 600 | Editorial hero |
| `--sys-type-headline-medium` | clamp(28px, 4vw, 36px) | 1.15 | 600 | Page headings |
| `--sys-type-title-large` | clamp(20px, 2.5vw, 24px) | 1.25 | 560 | Card and section titles |
| `--sys-type-body-large` | 16px | 1.50 | 450 | Body copy |
| `--sys-type-body-medium` | 14px | 1.50 | 450 | Supporting copy |
| `--sys-type-label-large` | 12px | 1.35 | 600 | Labels, eyebrow, captions |

Numeric data uses tabular figures (`font-variant-numeric: tabular-nums`). All scale tokens are applied through CSS so the whole site re-scales from a single source.

## 5. Material 3 tonal cards

Cards present classes, students and actions as layered surfaces. Each card sits on a tonal surface (`surface-container` or `surface-container-high`) with a subtle border, radius and elevation so related content groups visually without hard boxes.

- Base card: `surface` with a 1px `outline` border and `elevation-1` shadow.
- Emphasized card: `surface-container` with `elevation-2`.
- Selected / active state: `primary-container` with `on-primary` text and `elevation-3`.
- Hover (when not reduced-motion): subtle lift and a tonal border shift.

Tonal cards never compete with the navigation bar or hero; they recede into the section rhythm.

## 6. Navigation bar

A sticky Google-style top app bar spans the full width. Left side: CampusOS book mark + wordmark. Right side: role-scoped text navigation items (Staff, Students, Classes, Password, Sign out), each a minimum 44px touch target with visible keyboard focus.

- Selected item: `primary-container` fill, `on-primary` text, `aria-current="page"`.
- Unselected: `on-surface-variant` text on transparent.
- At narrow widths the bar compacts and navigation becomes a horizontally scrollable, touch-friendly row.
- The `Skip to content` link and focusable `main` region remain available on every screen.

## 7. Data tables

Student directory, attendance and marks/gradebook data render as native semantic `<table>` elements with `thead`, `tbody`, scoped header cells and `aria-describedby` row descriptions, preserving existing pagination, empty states and accessible row descriptions.

- Table wrapper scrolls horizontally on narrow screens without document overflow.
- Header cells: `label-large`, `on-surface-variant`, left-aligned text / right-aligned numeric.
- Body rows: `surface`, 1px `outline` divider, hover tonal tint, tabular figures for numbers.
- Sticky header column where appropriate so identity columns remain visible while scrolling marks/attendance.

## 8. Spacing and elevation

Spacing follows a 4/8px rhythm (`--sys-space-1` through `--sys-space-8`, 4px–40px). Components and sections align to this grid so hero, sections, cards and tables breathe with consistent rhythm.

Elevation uses three discrete Material 3 shadows:

- `--sys-elevation-1`: ordinary panels and cards.
- `--sys-elevation-2`: raised cards and emphasized surfaces.
- `--sys-elevation-3`: dialogs and the navigation bar scrim.

Surfaces use 8 / 14 / 22px radii (`--sys-radius-1`, `--sys-radius-2`, `--sys-radius-3`).

## 9. Reduced-motion accessibility

All micro-interactions (button press lift, card hover lift, reveal transitions) respect `prefers-reduced-motion: reduce`. Under reduced motion, transitions collapse to `0.01ms`, animations run once, and scroll behavior is instant — no layout-shifting motion, no disabling of focus or state changes. Dark-theme tokens and forced-color fallbacks are retained for every surface, card, table and navigation element.

The document keeps native semantic controls and descriptive labels; interactive controls have at least 44px targets, visible keyboard focus, and the layout reflows without horizontal document scrolling from 320px through wide desktop sizes.
