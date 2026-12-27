# CampusOS UI Design System

**Repository:** LAN-based Student Information System

**Branch:** `design/alphabet-design-system` (isolated; never merge to `main`, never force-push)

**Status:** Full staff-application visual redesign

## Purpose and boundaries

This document describes the shared visual system used by the CampusOS staff application. The visual language takes cues from contemporary material design: clear semantic color, layered surfaces, readable type, purposeful elevation, responsive components and direct feedback. The interface uses only CampusOS identity and locally bundled assets; it does not display third-party marks, wordmarks or copied artwork.

This is a presentation-layer change. It preserves existing routes, API contracts, authorization, student-record isolation, audit behavior, offline/LAN operation and copy describing the workflows. No schema, data flow or runtime dependency was added. No paid asset, service or API is used.

## CampusOS identity

The header keeps the existing inline book mark and `book.svg` favicon. The wordmark is now **CampusOS**, with **Student System** as its descriptor. The login message and workflow copy remain intact. The footer identifies the staff-facing, school-network context without suggesting an internet service.

## Tokens

`assets/site.css` is the source of truth. Components use semantic tokens rather than component-specific brand colors.

| Token | Light | Dark | Purpose |
|---|---|---|---|
| `--color-bg` | `#f3f6f8` | `#101b20` | App canvas |
| `--color-paper` | `#ffffff` | `#1a292e` | Surface and controls |
| `--color-paper-raised` | `#ffffff` | `#1b2b30` | Raised panels |
| `--color-ink` | `#182c32` | `#eaf3f1` | Primary text |
| `--color-sub` | `#52676d` | `#bdceca` | Supporting text |
| `--color-line` | `#d8e2e4` | `#34484b` | Dividers and borders |
| `--color-line-strong` | `#bdcccf` | `#52696c` | Form outlines |
| `--color-action` | `#155e53` | `#91d7bb` | Primary action and emphasis |
| `--color-action-soft` | `#e4f2ed` | `#233f39` | Selected and hover surfaces |
| `--color-error` | `#a52b19` | `#ffad99` | Errors and destructive actions |
| `--color-focus` | `#3576c8` | `#90bfff` | Visible keyboard focus |

Spacing follows a 4/8 px rhythm (`--space-1` through `--space-8`). Surfaces use 8, 14 and 22 px radii. Three shadow tokens distinguish ordinary panels, raised cards and dialogs. Type uses the local system sans-serif stack; no web fonts are requested. Numeric data uses tabular figures.

## Shared application shell

- A sticky desktop header places the unchanged book mark and CampusOS wordmark opposite the role-specific navigation.
- The current section has both a visual selected state and `aria-current="page"`. At narrow widths, navigation becomes a horizontally scrollable, touch-friendly row rather than overflowing the page.
- The centered content column starts each workflow with a consistent page heading, staff/role eyebrow, title and short context line.
- The `Skip to content` link, focusable main region, live status and alert regions are available on every screen.
- The footer is quiet, responsive and omitted from printed reports.
- The sign-in page keeps the existing school-network message, in a split branded welcome and form surface that stacks on phones.

## Components and workflow coverage

- **Surfaces:** `section` panels group related actions; `article` cards present classes. Subtle border, radius and elevation distinguish them from the canvas.
- **Record lists and tables:** shared `.row` records align identity, supporting details and actions at desktop widths, then reflow into stacked, full-width actions on phones. Existing pagination, empty states and accessible row descriptions remain unchanged.
- **Forms:** native labeled inputs, selects, dates and buttons share focus, hover, disabled and error states. Forms wrap on tablets and become a single column on small screens. Attendance and scores retain their per-student context and save behavior.
- **Navigation and actions:** rounded text actions maintain a clear primary/secondary hierarchy; sign-out remains distinct. Confirmation actions are handled with a locally rendered, native `<dialog>` for discarding edits, archiving/restoring a student, suspending staff and closing a class. Escape and Cancel dismiss; the action must be explicitly confirmed.
- **Feedback:** saved, working, offline, reconnect and error messages use the existing live regions with consistent status/error surfaces. No success state is shown before the server accepts a write.
- **Reports:** print controls, app chrome and notices are hidden for print; records avoid unnecessary page breaks and use black-on-white output. The complete-report API behavior is unchanged.

## Responsive, accessibility and LAN constraints

The layout is designed to reflow without horizontal document scrolling from 320 px through wide desktop sizes. Interactive controls have at least 44 px targets, visible keyboard focus, reduced-motion support, dark theme tokens and forced-color fallbacks. The document keeps native semantic controls and descriptive labels; the modal has a programmatic heading and message.

All application assets remain same-origin and local (`assets/site.css`, compiled `assets/app.js`, and the existing favicon). There are no CDNs, remote fonts, telemetry, student-data exports or third-party calls. Existing `BroadcastChannel`, session, CSRF, offline draft and print logic is preserved. Student data remains subject to the existing server-side role and assignment checks.

## Verification record for this redesign

- `npx tsc`: passed.
- Prettier check for `app.ts`, `assets/site.css` and `tsconfig.json`: passed.
- Ruff lint and formatting checks: passed.
- `manage.py check`: passed; no issues.
- `manage.py makemigrations --check --dry-run`: no model changes; database-history check warned because PostgreSQL is not available in this environment.
- `manage.py collectstatic --noinput`: passed.
- Local browser smoke of the rendered sign-in shell: 10 combinations (320, 375, 680, 681 and 1440 px, light and dark), zero axe violations, no document overflow, no undersized controls and no external requests.
- `test_ops_and_identity_hardening.py`: 4 passed. Full database-backed pytest and full browser workflow tests could not complete because this Windows checkout has no PostgreSQL service; the combined selected run had 18 passed and 50 database-setup errors. Full collection also stops on `test_recovery.py` importing POSIX-only `fcntl`.

These limits are environment constraints, not passing claims. Use the repository's cloud-only workflow (`CLOUD_DEVELOPMENT.md`) for the complete Linux/PostgreSQL/browser suite before release. No dependency, service or paid asset was added.
