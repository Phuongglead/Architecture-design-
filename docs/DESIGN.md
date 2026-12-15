# Design — "Paper & Ink"

A confident **warm-editorial** system: ivory paper, near-black ink, one decisive
burnt-sienna accent, a serif display + clean sans chrome + mono labels. Two
surfaces share one component kit — a light **page** (authoring, dashboards) and a
dark warm **stage** (the lecture). The live `/styleguide` route renders every
token and component; this file is the written companion.

## Tokens (`app/globals.css` `:root`)

**Color**
- Paper: `--paper #FAF7F1` · `--paper-2 #F3EEE4` · `--paper-3 #E9E2D4`; surfaces `--surface #FFF` / `--surface-2 #FBF9F4`.
- Ink: `--ink #1C1916` · `--ink-2 #57514A` · `--ink-3 #8A8278` · `--ink-4 #B8AE9F`.
- Lines: `--line #E7DFD1` · `--line-2 #F0EADD`.
- Accent (burnt sienna): `--accent #C0532A` · `-2 #D9712F` · `-3 #ECA46A` · `--accent-wash #F7ECE0`.
- Functional: `--blue #2F5D8A` (analytics/links); status `--good #2F7D52` / `--warn #B4843A` / `--bad #B4453A` / `--info #3B6EA5` (+ `*-wash`).
- Stage (warm charcoal, never cold slate): `--stage #211C16` · `-2 #2A241C` · `-3 #342D22`.

**Radii** `--r-sm 10` · `--r 14` · `--r-lg 20` · `--r-xl 26`. **Shadows** warm, low-spread (`--sh-1/2/3`).

**Type**
- Display **Fraunces** — hero, page H1, slide titles.
- Reading serif **Newsreader** — slide body + lecture scripts (measure ~62ch).
- UI sans **Inter** — nav, buttons, forms, tables.
- Mono **Spline Sans Mono** — kicker labels, badges, citations, every number (tabular-nums), `.16em` uppercase.
- Scale: display 44 / H1 30 / H2 22 / body 15 / small 12.5 / mono-label 11.

## Editorial signatures
- Mono **kicker** labels over headings (`CHAPTER 1 · FOUNDATIONS`).
- Hairline rules, generous margins, reading-measure caps.
- **Footnote-style citations** for grounded AI answers (small-caps `Ch.1 · Slide 3`).
- Tabular mono for all numbers (scores, %, slide N/M).
- **Lumen** avatar — a luminous warm water-drop with three states: `idle`
  (4.4s breathing), `speaking` (faster bob + emitted ripples + animated mouth,
  driven by TTS word boundaries), `thinking` (slow pulse + drifting eyes).
  Faceless below 34px so it doubles as the brand mark. Respects
  `prefers-reduced-motion`.

## Component kit (`components/`)
`Badge` (tone pips) · `Bar` / `Ring` (progress) · `Stat` · `Skeleton` / `Spinner`
/ `Empty` · `Modal` + `ConfirmModal` · `Toast` · `AppShell` (sidebar) · `Guard`
(auth+role) · `Lumen` · `Icon` (single-path SVG set) · `AskPanel` (streamed Q&A)
· `QuizBuilder` · `NotificationBell` (sidebar bell — polls `/notifications`,
unread pip, mark-read, deep-links to the alert's route).

## Screens
- **Auth** — split editorial sign-in/register (role pick), profile.
- **Chrome (both roles)** — sidebar with a **notification bell**: unread pip,
  dropdown of recent alerts (e.g. "Lecture is ready"), click marks read and
  deep-links to the relevant screen. Polls `/notifications` every 30s.
- **Teacher** — course list + create; course detail (join code, chapters, KPIs,
  avatar/voice config, publish-with-validation); chapter author (3-col: slide
  list / slide+script editor / materials; AI generate with job polling; approve;
  **Add/Edit quiz**; **debounced script autosave** with a "Saved" indicator);
  **analytics** (KPIs, student table with engagement badges, per-chapter slide
  heatmaps, CSV export).
- **Student** — dashboard (completion ring, streak, quiz history, **Lumen study
  suggestions**); My Courses (+ join by code); **learning stage** (dark; Lumen +
  TTS narration synced to a typewriter caption, auto-advance, prev/next,
  continuous progress sync, pause-to-ask); **end-of-lecture quiz prompt** (when
  the final slide finishes narrating and a quiz exists); quiz delivery + score
  ring + retake.

## Backend architecture

The backend design (layers, subsystems behind interfaces, use-case realizations,
state machines, database mapping) is documented in the IT3120 report,
[`docs/bao-cao`](bao-cao) — Chương 4 — with the PlantUML sources in [`docs/uml`](uml).
