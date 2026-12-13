# Frontend Design System

A complete record of the visual language, interaction patterns, component architecture, and implementation details used in this project. Written to be portable — everything here can be used to establish the same design system in a new project from scratch.

**Scope:** the web app (`frontend/`) only. iOS and watchOS have their own design docs at `ios/docs/design-system.md` and `ios/docs/ios-interactive-design.md`. Modality and phase hex values are shared across all three platforms — see §8.9 before changing any of them.

### Reading the divergence callouts

Where this document and the code disagree, the divergence is marked inline at the rule it affects, in one of two forms:

> **Code diverges — code is correct.** The rule below has been rewritten to describe what the code does. No code change needed.

> **Code diverges — doc is correct.** The rule below is the target. The code has drifted and should be brought back. Tracked in `docs/frontend-fix-plan.md`.

Anything not marked is believed to match the code as of 2026-07-30; §1.7, §1.8, §9.0–§9.1, §9.9–§9.10, §11.2–§11.9, §12.1, §13.1 and §17.2–§17.5 as of 2026-11-11 (roadmap item 19, which brings the rest up to date phase by phase).

---

## Table of Contents

1. [Design Philosophy](#1-design-philosophy)
2. [Technology Stack](#2-technology-stack)
3. [Color Architecture](#3-color-architecture)
4. [Typography](#4-typography)
5. [Spacing & Layout](#5-spacing--layout)
6. [Border, Radius & Shadow](#6-border-radius--shadow)
7. [Component Library](#7-component-library)
8. [Semantic Color Systems](#8-semantic-color-systems)
9. [Motion & Animation](#9-motion--animation)
10. [Interaction Patterns](#10-interaction-patterns)
11. [State Variations](#11-state-variations)
12. [Data Visualization](#12-data-visualization)
13. [Page & Layout Patterns](#13-page--layout-patterns)
14. [Responsive Design](#14-responsive-design)
15. [Icon System](#15-icon-system)
16. [Implementation Checklist](#16-implementation-checklist)
17. [Tab Header Pattern](#17-tab-header-pattern)

**Companion doc:** `docs/frontend-fix-plan.md` — the prioritized work list for every **"doc is correct"** divergence flagged below, i.e. the places where the code should change to meet this spec.

---

## 1. Design Philosophy

### 1.1 Core Principle: Substance Over Decoration

The UI exists to serve data, not to look impressive. Every visual element — color, motion, shadow, border — earns its place by conveying information or guiding attention. Decoration for its own sake is a failure mode.

Practical consequences:
- Color is used semantically (modality type, phase, completion state) rather than aesthetically
- Motion communicates transitions and state changes, not personality
- Whitespace communicates grouping and hierarchy, not generosity
- Shadows are used sparingly to establish elevation, not depth for its own sake

### 1.2 Dark-First, Theme-Capable

The application is built dark-first. The default theme is a dark navy/slate with amber primary. A light theme is available, along with Military (olive + monospace) and Zen (warm off-white + serif) variants. All color decisions use CSS custom properties — no hardcoded hex values in components.

This means:
- Never use raw Tailwind color classes (`bg-zinc-900`, `text-white`) for structural UI — use semantic tokens (`bg-background`, `text-foreground`)
- Reserve raw color classes for *semantic* color systems (modality badges, phase indicators, completion states) where the specific color is the point
- Every component works in all four themes without modification

### 1.3 Dense but Breathable

The app displays complex training data (7-day schedules, multi-session days, exercise lists with load prescriptions) in a compact interface. The challenge is presenting density without feeling overwhelming.

Solution: tight internal spacing within components, generous spacing between components. A session card is compact (`p-3`). The gap between session cards is comfortable (`space-y-2`). The gap between sections on a page is generous (`space-y-6`).

### 1.4 Progressive Disclosure

The interface reveals complexity as needed. The dashboard shows a week at a glance. Clicking a day opens a panel with sessions. Clicking a session opens the full detail. Each level only shows what the user needs at that moment.

This shapes component design: always have a collapsed/summary state and an expanded/detail state. EmptyState components should offer a clear path forward. Loading states should show the skeleton of what's coming.

### 1.5 Motion with Purpose

Animation serves three functions:
1. **Orientation** — page transitions tell the user where they are in the application
2. **Feedback** — micro-interactions confirm that an action was registered
3. **Continuity** — staggered list entries help the eye follow newly appearing content

Animation never serves as flair. Durations are kept short (150–300ms). Nothing blocks the user. Exit animations are always faster than entry animations.

### 1.6 Accessibility as Foundation

Radix UI primitives handle ARIA roles, keyboard navigation, and focus management. The design builds on top of this — it does not override it. Focus rings are always visible. Color is never the sole conveyor of meaning (icons and text labels accompany color).

> **Partially resolved 2026-07-30.** This was the least-honored principle in the document. Radix carries roles, keyboard, and focus for free, which made the first 80% feel solved; the remaining 20% — the parts Radix cannot infer — had never been done.
>
> | Gap | Status |
> |---|---|
> | Reduced motion unimplemented (FIX-2) | ✅ `MotionConfig` at the app root + `DumbbellLoader` gated |
> | Light-mode semantic text at ~2.3:1 (FIX-1) | ✅ every semantic system on the `-700`/`-300` pairing |
> | Icon-only buttons unnamed (FIX-8) | ✅ all 7 `size="icon"` buttons labeled |
>
> All three are closed. The remaining accessibility work is verification rather than repair — a contrast regression test (so this cannot silently return) and a keyboard/VoiceOver pass. Tracked in `docs/frontend-fix-plan.md`.

**What "foundation" obliges, concretely.** A component is not finished until:

- Every interactive element has an accessible name — visible text, or `aria-label` when the control is icon-only
- Every animation over a few pixels of travel has a reduced-motion answer (§9.10)
- Every color-carried meaning is duplicated in text or icon
- Every text/background pair clears 4.5:1 **in all four themes**, not just the one being developed in
- Focus is visible on every focusable element (Radix gives this; do not remove it with `outline-none` unless a `focus-visible:ring` replaces it)

### 1.7 The Design Language

The phone states its language in seven short rules (`ios/docs/design-system.md` §1); these
are the same ones in the web's idiom. A screen that follows them reads as the same product
on either client. §1.8 says where each lives in code and what holds it.

1. **Content is solid; chrome is quiet.** Cards, rows and charts sit on `bg-card`, opaque.
   Blur and translucency belong to what floats over content — the sheet's scrim, the
   drawer, a sticky bar — never to the content itself.
2. **One colour says "do this", another says "done".** The theme's `--action` (its primary:
   amber in Light and Dark, khaki in Military, clay in Zen) is the one filled button of a
   view and the selected state. `--done` (emerald) is completion and nothing else. A theme
   may choose both; it may not let them meet (§8.10 holds 55° of hue between them). Every
   other hue is data: a modality, a phase, a zone, a status.
3. **Nothing is behind hover or a gesture alone.** A pointer may reveal a shortcut; the
   action itself is on screen, focusable, and reachable by touch. A drag has a menu twin.
4. **Three states before content.** Every screen that loads answers loading (the shape of
   what is coming), failed (what went wrong, Try again) and empty (why, and the way
   forward). Content on screen is never replaced by a reload or by its failure.
5. **Every action answers, in place.** The control that was pressed shows pending, then
   the result where the athlete is looking. A toast is for a result that left the screen:
   the undo of a removal, a save that failed in the background.
6. **Motion has three jobs** (§1.5): it orients, it answers, it shows what changed.
   Anything else is still. One set of presets (`lib/motion.ts`), named as on the phone.
7. **Accessibility lives in the component.** The focus ring, the 44 px touch target, the
   accessible name, the chart's sentence and the reduced-motion answer are in the shared
   piece, so a screen gets them by using it — not by remembering them.

### 1.8 Every Rule in One Table

A rule is real when one module carries it and a check fails without it. Rules whose row
says *planned* are roadmap item 19's later phases; they are listed so the table is the
whole contract, and each gets its module and its check in the phase that lands it.

| Rule | Carried by | Held by |
|---|---|---|
| Durations, easings and springs are written once | `lib/motion.ts`; `--motion-*`, `ease-standard`, `ease-exit` (`styles/globals.css`) | `test/designRules.test.ts` — no transition, duration or easing literal, no `duration-200` / `ease-in-out` class, anywhere else |
| A page arrives and leaves the same way | `components/layout/Page.tsx`; `RootLayout` keys the outlet by path | `designRules` — no page writes its own transition |
| Reduce Motion stops movement, keeps fades | `<MotionConfig reducedMotion="user">` (`App.tsx`); the `prefers-reduced-motion` block in `globals.css` | by construction: both are global (§9.10) |
| "Do this" and "done" are two colours in every theme | `--action`, `--done` and their foregrounds, per theme | `test/semanticContrast.test.ts` — ≥ 55° of hue apart, AA for the text on each fill |
| Semantic text clears AA in all four themes | `lib/modalityColors`, `phaseColors`, `completionColors`, `statusColors`, `movementColors` | `semanticContrast` (§8.10) |
| Modality and phase colours, labels and icons are generated | `lib/gen/clientVocab.ts` (`tools/gen_client_vocab.py`) | `test_client_vocab.py` |
| Three states before content | `components/shared/states/` (`loadPhase`, `LoadingState`, `FailedState`, `QueryState`), `ErrorBanner` `onRetry`, `ui/spinner.tsx`, `RouteErrorBoundary` (§11.2) | `loadPhase.test.ts`; no `animate-spin`, `animate-pulse`, "Loading…", bare `error.message` or new `border-dashed` outside the owners |
| Every action answers in place | `Button` `loading` (`ui/button.tsx`), `DoneMark`, `lib/announce.ts` + `LiveRegion` (§11.5, §11.7, §11.8) | `button.test.tsx`; `designRules` — no label that changes while pending |
| A toast only where the answer has left the screen | `lib/toast.ts` (`toast.undo`, `toast.failed`), `components/shared/Toaster.tsx`; `ConfirmDialog` for what cannot be undone (§11.6) | `toast.test.ts`; `designRules` — sonner imported nowhere else, no `window.confirm` |
| One tab selector, one page header | `components/layout/SubTabs.tsx`, `PageHeader.tsx` (§17) | `SubTabs.test.tsx` (arrow keys, roving tab stop); `designRules` — no hand-written header row, `role="tablist"` or `TabSelector` |
| What changed is shown, not swapped | `components/motion/` — `RollingNumber`, `TabPanels`, `Collapse`, `PresenceList`, `Stagger` (§11.9) | `RollingNumber.test.tsx`; `designRules` — no `initial` / `animate` / `exit` / `whileTap` literal outside `components/motion`, `components/layout` and `lib/motion.ts` |
| Charts draw once, and not at all under Reduce Motion | `lib/chartMotion.ts` (`useChartEntry`, §12.1) | `chartMotion.test.ts`; `designRules` — every series starts `{...drawIn}`, no Recharts animation prop elsewhere |
| The navigation drawer starts closed | `RootLayout` over `ui/sheet`; `uiStore.mobileNavOpen`, never persisted (§13.1) | `designRules` |
| What can be clicked is a button or a link | `<button>` / `<Link>`; a card with controls inside takes one stretched button under its content (`WeekOverview`'s `SessionCard`, `WorkoutRow`) (§11.10) | `designRules` — no `onClick` or `role="button"` on a `div`, `span`, `li`, row, cell or `Card` |
| No control waits for a hover | the row's "…" menu (`ui/dropdown-menu`); `.reveal` inside `.reveal-host` (`globals.css`) for a pointer's shortcut, shown on focus and on touch | `designRules` — no `opacity-0` / `invisible` with `group-hover` |
| Focus, press and the touch target are written once | `globals.css`: the `:focus-visible` ring, the press on a button, the 44 px hit area under `pointer: coarse` | `designRules` — the three blocks exist; no `outline-none` without a focus style on the same element |
| A button explains itself | `components/shared/Tip.tsx` (`Tip`, `Keys`, `TipProvider` in `App.tsx`) | `designRules` — no `title` on a button, no second `TooltipProvider` |
| A drag has a keyboard and a menu | `lib/dndKeyboard.ts`, dnd-kit `KeyboardSensor` and announcements, *Move to* in the card's menu (`WeekOverview`) | `dndKeyboard.test.ts`; `designRules` |
| One list of keyboard shortcuts | `lib/shortcuts.ts`, `components/layout/Shortcuts.tsx` (`?` lists them) | `shortcuts.test.ts`; `designRules` — no other `keydown` listener on the window |
| Back returns to where you were | `lib/useScrollRestore.ts` (per history entry); `TabPanels` carries it; `components/layout/ScrollPanel.tsx` for a tab's or topic's body that scrolls by itself | `useScrollRestore.test.ts` |
| Done is `--done`; a verdict is `--good` / `--warn` / `--bad` | the tokens per theme (`globals.css`); `lib/completionColors.ts`, `lib/statusColors.ts` (§8.3, §8.8, §8.12) | `semanticContrast` — each token AA as text on the page, a card and its own tint in every theme; `designRules` — no raw `emerald-` / `green-` class, and no raw `amber-` / `orange-` / `yellow-` / `red-` / `rose-` outside the colour modules |
| Hue is data, and it has a name | `lib/dataColors.ts` beside the modality, phase, zone and movement modules (§8.12) | `designRules` — no hex literal in a component |
| A chart reads its numbers | `components/shared/ChartFrame.tsx`, `lib/chartSummary.ts` (§12.11) | `chartSummary.test.ts`; `designRules` — no Recharts container outside `ChartFrame`, no frame without a label |
| The page can be skipped to and has one name | the skip link and `main#main` in `RootLayout`; `PageHeader`'s `h1` | `designRules`; `eslint-plugin-jsx-a11y` (recommended) in `npm run lint` |
| In Explore a modality is an icon in its colour, never a surface | `components/shared/ModalityMark.tsx` (§8.1, §13.7) | `ModalityMark.test.tsx`; `designRules` — no `modalityHex(` under `explore/philosophy`, `explore/compare` or `sessions` but a block's `accent` |
| A method's sessions are browsed in one component | `components/sessions/SessionBrowser.tsx`, `lib/sessionBrowser.ts` (§13.13) | `sessionBrowser.test.ts`, `SessionBrowser.test.tsx` on `mocks/fixtures/philosophy-describe.json`, which `test_explore_philosophy.py` holds to the server |
| A workout is drawn in blocks | `components/blocks/WorkoutBlocks.tsx`, `lib/blocks.ts` (§13.12); the server's `blocks` (`src/session_blocks.py`) | `WorkoutBlocks.test.tsx` on `mocks/fixtures/blocks.json`, which `test_session_blocks.py` writes |

**Adding a rule.** Put it in one module, convert every call site in the same change, add
the row here and the line to `designRules.test.ts`. No baseline is kept: a ban lands with
its conversions, so the test is green the day it is written and red the day someone types
the thing by hand again.

---

## 2. Technology Stack

```
React 19 + Vite 8 + TypeScript 5.9
Tailwind CSS v4 (@tailwindcss/vite)
shadcn/ui (Radix UI primitives + custom styling)
Framer Motion v12
next-themes v0.4          (theme class switching — see §3.1)
tw-animate-css v1.4       (keyframe utilities)
@dnd-kit/core v6          (drag-and-drop)
Recharts v3               (data visualization — see §12)
react-leaflet v5 + leaflet v1.9   (GPS route maps)
CesiumJS (runtime CDN load, no npm dep)  (Swiss 3D terrain)
date-fns v4               (all date math — never hand-rolled)
react-day-picker v9       (calendar primitive behind ui/calendar.tsx)
Lucide React v1.7 (icons)
class-variance-authority (CVA, component variants)
clsx + tailwind-merge (cn() utility)
```

**Data / infra deps** (not design-system concerns, listed so the stack reads complete): `@tanstack/react-query` v5, `zustand` v5, `@supabase/supabase-js` v2, `axios`, `msw` v2, `react-router-dom` v7.

**Radix primitives in use:** alert-dialog, checkbox, dialog, label, popover, progress, scroll-area, select, separator, slider, slot, switch, tabs, toggle, tooltip.

### The `cn()` Utility

Every component uses `cn()` for conditional class composition. It merges Tailwind classes correctly (later classes win) and handles conditionals cleanly.

```typescript
import { clsx, type ClassValue } from 'clsx'
import { twMerge } from 'tailwind-merge'

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs))
}
```

Usage:
```tsx
className={cn(
  'base classes always applied',
  isComplete && 'bg-emerald-500/10 text-emerald-500',
  isToday && 'bg-primary text-primary-foreground',
  className   // always accept external className as override
)}
```

---

## 3. Color Architecture

### 3.1 CSS Custom Properties

> **Code diverges — code is correct.** An earlier revision of this section showed `:root` holding the *dark* palette and a `.light` class overriding it. That is backwards. `:root` holds the **light** palette and `.dark` overrides it — the conventional cascade, and the one `next-themes` expects. Section rewritten to match `src/styles/globals.css`.

All colors live in `src/styles/globals.css` as CSS custom properties. Components reference tokens, never raw values.

**How themes are applied.** `next-themes` writes a single class onto `<html>`. `:root` is the light baseline; `.dark`, `.military`, and `.zen` override it. Configured in `src/App.tsx:45`:

```tsx
<ThemeProvider attribute="class" defaultTheme="dark" enableSystem={false}
               themes={['light', 'dark', 'military', 'zen']}>
```

**"Dark-first" means dark is the default theme, not that dark is the base cascade layer.** `defaultTheme="dark"` and `enableSystem={false}` — a first-time visitor gets dark regardless of OS preference. Light is a deliberate opt-in, not a fallback.

**Tailwind v4 token bridge.** Tailwind v4 has no JS config; utilities are generated from an `@theme inline` block that maps each custom property to a `--color-*` name. This block is load-bearing — a token with no entry here produces no utility class:

```css
@theme inline {
  --color-background: var(--background);
  --color-foreground: var(--foreground);
  --color-card:       var(--card);
  /* … popover, primary, secondary, muted, accent, destructive, border, input, ring */

  --radius-sm: calc(var(--radius) - 4px);
  --radius-md: calc(var(--radius) - 2px);
  --radius-lg: var(--radius);
  --radius-xl: calc(var(--radius) + 4px);

  --font-sans: var(--font-sans-family);
  --font-mono: var(--font-mono-family);
}
```

Radius utilities derive from a single `--radius` token, so a theme can reshape the whole app by setting one value (Military uses `0.25rem`, Zen `0.75rem`).

**Light theme (`:root` — the base cascade):**
```css
:root {
  --background:        oklch(1 0 0);
  --foreground:        oklch(0.141 0.005 285.823);
  --card:              oklch(1 0 0);
  --card-foreground:   oklch(0.141 0.005 285.823);
  --primary:           oklch(0.769 0.188 70.08);     /* amber-500 */
  --primary-foreground: oklch(0.282 0.065 51.617);
  --secondary:         oklch(0.967 0.001 286.375);
  --muted:             oklch(0.967 0.001 286.375);
  --muted-foreground:  oklch(0.552 0.016 285.938);
  --destructive:       oklch(0.577 0.245 27.325);
  --border:            oklch(0.92 0.004 286.32);
  --input:             oklch(0.92 0.004 286.32);
  --ring:              oklch(0.769 0.188 70.08);
  --radius:            0.5rem;
  --font-sans-family:  ui-sans-serif, system-ui, sans-serif;
  --font-mono-family:  ui-monospace, "Cascadia Code", "Source Code Pro", Menlo, monospace;
}
```

**Dark theme (`.dark` — the default):**
```css
.dark {
  --background:        oklch(0.141 0.005 285.823);  /* dark navy */
  --foreground:        oklch(0.985 0 0);             /* near-white */
  --card:              oklch(0.21 0.006 285.885);    /* slightly lighter navy */
  --card-foreground:   oklch(0.985 0 0);
  --primary:           oklch(0.769 0.188 70.08);     /* amber — unchanged */
  --primary-foreground: oklch(0.282 0.065 51.617);
  --secondary:         oklch(0.274 0.006 286.033);
  --muted:             oklch(0.274 0.006 286.033);
  --muted-foreground:  oklch(0.705 0.015 286.067);   /* NOT 0.552 — brighter than light */
  --destructive:       oklch(0.704 0.191 22.216);
  --border:            oklch(1 0 0 / 10%);           /* white 10% */
  --input:             oklch(1 0 0 / 15%);           /* white 15% */
  --ring:              oklch(0.769 0.188 70.08);
}
```

Note `--muted-foreground` is *lighter* in dark mode (0.705) than in light mode (0.552). Both are pulling away from their own background — the token is "recede by roughly this much," not a fixed gray.

**Key principle:** `--primary` (amber) is identical in light and dark. Brand color is consistent. Military and Zen deliberately break this — they are character themes, not light/dark variants of one identity.

### 3.1.1 Character Themes (Military, Zen)

Military and Zen go beyond token swaps. They are the only places in the app where a theme owns typography, texture, and scrollbar chrome:

| | Military | Zen |
|---|---|---|
| `--primary` | khaki `oklch(0.72 0.11 95)` | clay `oklch(0.56 0.11 45)` |
| `--done` | emerald-400 | emerald-600 |
| `--radius` | `0.25rem` (hard corners) | `0.75rem` (soft) |
| Font | `"IBM Plex Mono"` — sans *and* mono slots | `"Lora", Georgia, serif` |
| Body texture | 20px radial dot-grid in olive @ 14% | two soft radial gradient washes (sage NW, stone SE) |
| Letter-spacing | `-0.01em` (tightened) | `0.012em` + `line-height: 1.65` |
| Scrollbar | 4px, square thumb | 6px, pill thumb |

**The primary is never green.** Until 2026-11-11 Military's primary was olive and Zen's sage — 33° and 10° of hue from the emerald that means done, so every primary button looked finished. The olive and the sage stay where they are texture (the dot grid, the washes, the scrollbar); the action colour moved, and §8.10's guard fails a theme that brings them back together.

**Rule for new themes:** override tokens in a class block, define `--done` and keep it 55° of hue from `--primary`, and only reach for `body` background-image / letter-spacing if the theme is a *character* theme. Light and dark must stay texture-free.

**Web fonts:** `IBM Plex Mono` and `Lora` are loaded from Google Fonts in `index.html:9-11` (`preconnect` ×2 + one stylesheet `<link>`, `display=swap`). This is the only external font dependency in the app. Note it loads **unconditionally**, so light and dark users pay for two fonts they never render — see `docs/frontend-fix-plan.md` for the deferred-load option.

### 3.2 Tailwind Token Mapping

| Tailwind class | What it maps to |
|---|---|
| `bg-background` | Page background |
| `bg-card` | Card/panel surface |
| `bg-muted` | Subtle backgrounds (inputs, tabs, skeletons) |
| `bg-primary` | Primary action backgrounds |
| `bg-accent` | Hover state backgrounds |
| `text-foreground` | Primary text |
| `text-muted-foreground` | Secondary/caption text |
| `text-primary` | Brand-colored text (load specs, active states) |
| `border-border` | Default borders |
| `border-input` | Form control borders |
| `ring-ring` | Focus rings |

### 3.3 Opacity Modifier Convention

Opacity suffixes encode information density and hierarchy:

| Suffix | Use |
|---|---|
| `/5` | Extremely subtle background tint (completion states) |
| `/10` | Light semantic background (complete, error bg) |
| `/15` | Badge backgrounds (standard) |
| `/20` | Hover variant of semantic bg |
| `/30` | Semantic borders (complete, dashed outlines) |
| `/40` | Hover borders, interactive borders |
| `/50` | Mid-opacity icons, disabled states |
| `/60` | Active/selected borders |
| `/80` | Overlay backdrops |

Example — completion state:
```tsx
// All three use the same /N scale, just different properties
className="border-emerald-500/30 bg-emerald-500/10 text-emerald-500"
//         ← border      →  ← bg          →  ← text: full opacity
```

---

## 4. Typography

### 4.1 Font Stack

**Default (all themes):**
```css
font-family: ui-sans-serif, system-ui, sans-serif;
font-family: ui-monospace, "Cascadia Code", "Source Code Pro", Menlo, monospace;
```

**Military theme override:**
```css
font-family: "IBM Plex Mono", ui-monospace, monospace;
```

**Zen theme override:**
```css
font-family: "Lora", Georgia, serif;   /* sans slot only — mono stays system */
```

Light and dark render entirely in system fonts — zero layout cost, no FOUT. Military and Zen use web fonts served from Google Fonts, declared once in `index.html` (see §3.1.1). Military overrides *both* the sans and mono slots with IBM Plex Mono; Zen overrides only the sans slot, so load prescriptions stay in the system mono face and remain scannable.

### 4.2 Scale

| Role | Size | Weight | Tracking | Usage |
|---|---|---|---|---|
| Page title | `text-2xl` (24px) | `font-bold` | `tracking-tight` | Dashboard H1 |
| Section label | `text-xs` uppercase | `font-semibold` | `tracking-wider` | Cards headers, group labels |
| Card title | `text-sm` (14px) | `font-semibold` | — | Component titles |
| Body | `text-sm` (14px) | `font-medium` | — | Primary readable text |
| Label | `text-sm` (14px) | `font-medium` | — | Form labels |
| Caption | `text-xs` (12px) | — | — | Metadata, timestamps |
| Micro | `text-[10px]` | `font-semibold` | — | Badges, tags, tight labels |
| Mono | `text-xs font-mono` | — | — | Load specs (`3×5 @ 85%`) |

### 4.3 Hierarchy in Practice

Three levels of text prominence, achieved through size + color, never weight alone:

```tsx
<h3 className="text-sm font-semibold text-foreground">    {/* Primary */}
<p  className="text-xs text-muted-foreground">            {/* Secondary */}
<p  className="text-[10px] text-muted-foreground/70">     {/* Tertiary */}
```

Load prescriptions use monospace + primary color to make them scannable at a glance:
```tsx
<p className="text-xs font-mono text-primary">3×5 @ 85% 1RM</p>
```

### 4.4 Truncation

Always truncate text that may overflow its container. Never let text break layout:
```tsx
<p className="text-xs font-semibold truncate">{session.archetype.name}</p>
<div className="min-w-0 flex-1">   {/* flex children need min-w-0 to truncate */}
```

---

## 5. Spacing & Layout

### 5.1 Base Unit

The spacing system is built on `0.25rem` (4px) increments, with `0.5rem` (8px) as the effective base unit for most decisions.

### 5.2 Component Internal Padding

| Component type | Padding |
|---|---|
| Card (standard) | `p-6` (24px) |
| Card (compact) | `p-4` or `p-3` |
| Session card | `p-3` |
| Exercise row | `p-4` |
| Badge | `px-2.5 py-0.5` |
| Badge (small) | `px-1.5 py-0.5` (or `px-2 py-0.5`) |
| Button (default) | `px-4 py-2` (h-10) |
| Button (sm) | `px-3` (h-9) |
| Sheet/panel content | `px-5 py-4` or `p-5` |
| Page content | `p-6` |
| Sidebar nav | `p-2` with `space-y-0.5` |

### 5.3 Gap / Space Scale

| Value | Use |
|---|---|
| `gap-1` / `space-y-1` | Tightest: badge groups, nav items |
| `gap-1.5` / `space-y-1.5` | Icon + label pairs, card header fields |
| `gap-2` / `space-y-2` | Standard within-component spacing |
| `gap-3` / `space-y-3` | Between related elements in a form |
| `gap-4` / `space-y-4` | Between sections within a component |
| `gap-6` / `space-y-6` | Between major sections on a page |
| `gap-1.5` | WeekCalendar day grid |

### 5.4 Layout Structure

**App shell:**
```
┌─────────────────────────────────────────────┐
│ Sidebar (w-56, hidden on mobile)            │
├─────────────────────────────────────────────┤
│ TopBar (h-14, visible on mobile)            │
├───────────┬─────────────────────────────────┤
│           │                                 │
│  Main     │  Right panel (AnimatePresence,  │
│  content  │  w-[420px], slides in/out)      │
│  (flex-1) │                                 │
│           │                                 │
└───────────┴─────────────────────────────────┘
```

**Page content max-width:** `max-w-5xl` on wide pages, `max-w-2xl` on focused flows (builder), `max-w-md` on sheets.

**Standard page structure:**
```tsx
<motion.div className="flex h-full flex-col overflow-hidden">
  {/* Optional sticky header with border-b */}
  <div className="border-b bg-card/50 px-6 py-3 shrink-0">...</div>

  {/* Scrollable content */}
  <div className="flex-1 overflow-y-auto p-6 space-y-6">
    ...
  </div>
</motion.div>
```

---

## 6. Border, Radius & Shadow

### 6.1 Border Radius

| Class | px | Use |
|---|---|---|
| `rounded-sm` | 2px | Almost never |
| `rounded-md` | 6px | Buttons (sm), small chips |
| `rounded-lg` | 8px | Cards, inputs, session cards, dialogs |
| `rounded-xl` | 12px | Large panels, TodaySession card |
| `rounded-full` | 999px | Badges, switches, numbered circles |

**Rule:** Nested elements use the same or smaller radius than their parent. A `rounded-lg` card contains `rounded-md` buttons.

### 6.2 Border Styling

Default border: `border border-border` — one pixel, CSS token.

| Pattern | Use |
|---|---|
| `border-dashed border-border/50` | Empty states, rest day cells |
| `border-dashed border-border/60` | TodaySession rest day |
| `hover:border-primary/40` | Hover state on interactive cards |
| `hover:border-primary/50` | Slightly stronger hover |
| `border-emerald-500/30` | Session complete state |
| `border-destructive/40` | Error/destructive alert |

**Transparent borders on semantic elements:** Using `border border-{color}/30` (not `border-transparent`) means the border slot is always occupied — no layout shift when border appears on hover.

### 6.3 Shadow

Shadows are used minimally:

| Class | Use |
|---|---|
| `shadow-sm` | Cards on hover, TodaySession card |
| `shadow-md` | Popover content, drag ghost |
| `shadow-lg` | Dialog overlays |
| `shadow-xl` | Dragging session card |
| No shadow | Most components at rest |

---

## 7. Component Library

### 7.1 Architecture

Components are Radix UI primitives wrapped with shadcn/ui styling patterns. The wrapping follows three principles:

1. **CVA for variants** — `cva()` defines the variant/size matrix; `cn()` applies it
2. **`className` always forwarded** — every component accepts and applies external `className` as a final override
3. **`asChild` on interactive wrappers** — allows polymorphic rendering (`<Button asChild><Link/></Button>`)

### 7.2 Button

```typescript
const buttonVariants = cva(
  'inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-md text-sm font-medium ring-offset-background transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 disabled:pointer-events-none disabled:opacity-50',
  {
    variants: {
      variant: {
        default:     'bg-primary text-primary-foreground hover:bg-primary/90',
        destructive: 'bg-destructive text-destructive-foreground hover:bg-destructive/90',
        outline:     'border border-input bg-background hover:bg-accent hover:text-accent-foreground',
        secondary:   'bg-secondary text-secondary-foreground hover:bg-secondary/80',
        ghost:       'hover:bg-accent hover:text-accent-foreground',
        link:        'text-primary underline-offset-4 hover:underline',
      },
      size: {
        default: 'h-10 px-4 py-2',
        sm:      'h-9 rounded-md px-3',
        lg:      'h-11 rounded-md px-8',
        icon:    'h-10 w-10',
      },
    },
    defaultVariants: { variant: 'default', size: 'default' },
  }
)
```

**Usage patterns:**
- Primary action: `<Button>` (default variant)
- Secondary/nav action: `<Button variant="outline" size="sm">`
- Icon-only: `<Button variant="ghost" size="icon">`
- Destructive: `<Button variant="destructive">`
- In-text link: `<Button variant="link">`

### 7.3 Card

```tsx
<Card>                                          {/* rounded-lg border bg-card shadow-sm */}
  <CardHeader>                                  {/* p-6, space-y-1.5 */}
    <CardTitle />                               {/* text-2xl font-semibold leading-none tracking-tight */}
    <CardDescription />                         {/* text-sm text-muted-foreground */}
  </CardHeader>
  <CardContent />                               {/* p-6 pt-0 */}
  <CardFooter />                                {/* p-6 pt-0 flex items-center */}
</Card>
```

### 7.4 Badge

```typescript
const badgeVariants = cva(
  'inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-semibold transition-colors',
  {
    variants: {
      variant: {
        default:     'border-transparent bg-primary text-primary-foreground',
        secondary:   'border-transparent bg-secondary text-secondary-foreground',
        destructive: 'border-transparent bg-destructive text-destructive-foreground',
        outline:     'text-foreground',
      },
    },
  }
)
```

Semantic badges (modality, phase) are not built on this variant — they use their own color tokens (see §8).

### 7.5 Tabs

```tsx
<Tabs defaultValue="browse">
  <TabsList className="mx-5 mt-4">                    {/* h-10 rounded-md bg-muted p-1 */}
    <TabsTrigger value="browse" className="flex-1">   {/* active: bg-background shadow-sm */}
      Browse
    </TabsTrigger>
  </TabsList>
  <TabsContent value="browse" className="mt-0">
    ...
  </TabsContent>
</Tabs>
```

**Layout note:** `TabsList` typically gets `shrink-0` when inside a flex column, and `TabsContent` gets `flex-1 flex flex-col overflow-hidden` to fill remaining space.

### 7.6 Sheet

The primary surface for contextual detail panels (replace session, day workout, exercise detail).

```tsx
<Sheet open={open} onOpenChange={onOpenChange}>
  <SheetContent side="right" className="sm:max-w-md flex flex-col p-0">
    <SheetHeader className="px-5 py-4 border-b shrink-0">
      <SheetTitle>...</SheetTitle>
    </SheetHeader>

    {/* Flexible body */}
    <div className="flex-1 flex flex-col overflow-hidden">
      ...
    </div>

    {/* Sticky footer (optional) */}
    <div className="px-5 py-4 border-t shrink-0">
      <Button className="w-full">Confirm</Button>
    </div>
  </SheetContent>
</Sheet>
```

**Width convention:** `sm:max-w-sm` (384px) for simple sheets, `sm:max-w-md` (448px) for sheets with forms or lists.

**Anatomy:** `p-0` on SheetContent + manual padding on children gives full control over what scrolls and what sticks.

#### 7.6.1 Adding a session; searching and previewing

**Adding** is `components/session/add/AddSessionSheet.tsx` (since 2026-12-02): a session added
on the fly to today or a later day, opened from Today's rest card (and "All done today"), the
"+" in every day's header from today on and the Program calendar's cells ("+ Add"). The header
names the day, says what it is ("an extra: it counts once you do it, and you can remove it")
and, where the stored program has them, what is heavy on the days around it. Everything the
sheet shows is one answer, `POST /sessions/add-options` (`api/sessions.ts`), asked again
whenever this session's settings change; pure logic is `lib/addSession.ts`.

- **For this session** (`SessionSettings.tsx`) is one line — "45 min · Intermediate ·
  Kettlebell, rings · Knee", marked *From your profile* or *Changed for this session* — that
  opens to length, level, how the athlete feels, `EquipmentPicker` and `InjuryPicker` (custom
  injuries too) and **Reset to profile**. It never writes the profile; what the profile does
  not say is listed as *Assumed*, in the server's words.
- **Describe** (first, where the server offers it): what the athlete wants in their own words,
  three examples written from the day, *How hard*, and **Write the session**
  (`POST /sessions/compose`) with how many are left today. A model writes it from the exercises
  those settings allow and the engine checks and loads it. Where describing is not turned on
  the tab is not drawn; where it is but cannot run now (today's used, no model) the reason is
  said and the button is off. Words too short are said under the field only after the first try.
- **Library**: every session of every method in view. A search field, *Kind* and *Method*
  selects with counts (This program · Your methods · each method), and **Only what fits** (on).
  Off, the rest is listed with the server's reason ("Needs sandbag", "Written for advanced",
  "Ruled out by Knee Meniscus Post-Op") and, for missing equipment only, its fix as a button
  ("Add sandbag for this session") that changes this session's settings. The order is the
  server's: what fits first, a session that loads what the days around load after the others.
  **Surprise me** picks one of the sessions shown.

Either way the session opens in full before anything is saved (`SessionPreviewPanel`, shared
with replacing): Back, its kind, name, minutes, exercise count and where it comes from ("via
Kelly Starrett / Built to Move", or "Written from your words" with the writer's reason), its
exercises in their blocks (§13.12) with each prescription, then **Add session** and
**Another**. A written session also has **Change it** (a sentence; the last draft goes back
with it) and, where the account may build sessions, **Keep in My sessions** (the draft posted
to `/manual/sessions`). An added session carries a dashed "Added" badge on its card.

**Removing** a session — one the athlete added or the program's own — is "Remove" on the
session panel and "Remove…" in the week grid's "…" menu, offered by `canRemoveSession`
(`lib/programEdits`): not for a session that is done or linked, one on a day behind the
athlete, or one with a done session after it on its day. It always asks first
(`components/session/RemoveSession.tsx`, `lib/useRemoveRule.ts`, §11.6): an added session plainly, the program's own
with what the program loses and Move as the other way (`removeSessionWords`; the phone's copy
is `RemoveRule`: change both). A refusal shows the server's sentence.

**Replacing** stays `ReplaceSessionSheet`: **Browse** lists every archetype to pick by hand,
**Search** finds another of the session's kind, and the same preview ends in **Replace
session** / **Search again**.

### 7.7 Dialog

For confirmations and focused actions. Smaller than sheets.

```tsx
<Dialog>
  <DialogContent className="sm:max-w-md">     {/* max-w-lg default */}
    <DialogHeader>
      <DialogTitle />
      <DialogDescription />
    </DialogHeader>
    {/* body */}
    <DialogFooter>
      <Button variant="outline" onClick={onClose}>Cancel</Button>
      <Button onClick={onConfirm}>Confirm</Button>
    </DialogFooter>
  </DialogContent>
</Dialog>
```

### 7.8 Input

```tsx
<Input
  className="h-9 text-sm"       {/* override size when compact */}
  placeholder="Search…"
  value={query}
  onChange={e => setQuery(e.target.value)}
  autoFocus                       {/* always autoFocus in modals/sheets */}
/>
```

Base: `h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-base focus-visible:ring-2 focus-visible:ring-ring`

### 7.9 Select

```tsx
<Select value={value} onValueChange={setValue}>
  <SelectTrigger className="h-9 text-xs">
    <SelectValue />
  </SelectTrigger>
  <SelectContent>
    <SelectItem value="normal">Normal</SelectItem>
  </SelectContent>
</Select>
```

### 7.10 Slider

```tsx
<Slider
  min={15}
  max={120}
  step={5}
  value={[value]}
  onValueChange={([v]) => setValue(v)}
  className="w-full"
/>
```

Track: `h-2 rounded-full bg-secondary`. Range: `bg-primary`. Thumb: `h-5 w-5 rounded-full border-2 border-primary bg-background`.

### 7.11 ScrollArea

Use instead of `overflow-y-auto` when you need styled scrollbars or need to avoid clipping box shadows:

```tsx
<ScrollArea className="h-[calc(100vh-260px)]">
  <div className="space-y-1.5 pb-2">
    {items.map(...)}
  </div>
</ScrollArea>
```

### 7.12 Separator

```tsx
<Separator />                    {/* horizontal, full width, h-[1px] bg-border */}
<Separator orientation="vertical" className="h-4" />
```

---

## 8. Semantic Color Systems

Domain-specific color vocabularies sit on top of the base token system. These use raw Tailwind color classes (not tokens) because the specific color is intentional information.

There are now **six** of them, each owning one axis of meaning. Two colors may look alike across two systems and still mean unrelated things — that is fine, because they never appear on the same axis:

| System | Lives in | Axis it encodes |
|---|---|---|
| Modality (§8.1) | `lib/modalityColors.ts` | *what kind of training* |
| Phase (§8.2) | `lib/phaseColors.ts` | *where in the program* |
| Completion (§8.3) | `lib/completionColors.ts` | *done or not done* |
| Fatigue (§8.4) | `SessionNotes` | *how hard it felt* (subjective, 1–5) |
| HR zone (§8.7) | `lib/hrZones.ts` | *measured intensity* |
| Readiness / status (§8.8) | `lib/statusColors.ts` | *how well is this going* |

### 8.1 Modality Colors

Training modalities are color-coded consistently everywhere: badges, session card top bars, chart series, drag ghost indicators.

**In Explore's philosophy pages the colour is on an icon and nowhere else** (since
2026-11-23). `components/shared/ModalityMark.tsx` draws what kind of training something
is — a session's own workout icon when it has one (§15.4), else the modality's lucide
icon, a flask for a test — tinted with the modality's `hex` and named with its label;
`tile` sets it on a neutral `bg-muted/60` square where it leads a card or a header. The
philosophy page, its landing cards, Compare and the session browser use it instead of
left borders, top stripes, tinted tags and fills, which had made every surface of the
page a modality colour and none of them legible. What stays coloured there is data whose
colour is the datum: the heart-rate zone bar, the phase-kind bar, a block's rail.

The `hex` field is the source of truth for anything that isn't a Tailwind class — chart fills, SVG strokes, inline `style` color bars — and is mirrored into the iOS and watchOS apps (§8.9).

```typescript
// lib/modalityColors.ts
const MODALITY_COLORS: Record<ModalityId, ModalityColor> = {
  max_strength:            { hex: '#ef4444', bg: 'bg-red-500/15',    text: 'text-red-700 dark:text-red-300',       border: 'border-red-500/40',    label: 'Max Strength' },
  strength_endurance:      { hex: '#f97316', bg: 'bg-orange-500/15', text: 'text-orange-700 dark:text-orange-300', border: 'border-orange-500/40', label: 'Strength Endurance' },
  relative_strength:       { hex: '#f43f5e', bg: 'bg-rose-500/15',   text: 'text-rose-700 dark:text-rose-300',     border: 'border-rose-500/40',   label: 'Relative Strength' },
  aerobic_base:            { hex: '#0ea5e9', bg: 'bg-sky-500/15',    text: 'text-sky-700 dark:text-sky-300',       border: 'border-sky-500/40',    label: 'Aerobic Base' },
  anaerobic_intervals:     { hex: '#06b6d4', bg: 'bg-cyan-500/15',   text: 'text-cyan-700 dark:text-cyan-300',     border: 'border-cyan-500/40',   label: 'Anaerobic Intervals' },
  mixed_modal_conditioning:{ hex: '#8b5cf6', bg: 'bg-violet-500/15', text: 'text-violet-700 dark:text-violet-300', border: 'border-violet-500/40', label: 'Mixed Modal' },
  power:                   { hex: '#eab308', bg: 'bg-yellow-500/15', text: 'text-yellow-700 dark:text-yellow-300', border: 'border-yellow-500/40', label: 'Power' },
  mobility:                { hex: '#10b981', bg: 'bg-emerald-500/15',text: 'text-emerald-700 dark:text-emerald-300',border:'border-emerald-500/40',label: 'Mobility' },
  movement_skill:          { hex: '#14b8a6', bg: 'bg-teal-500/15',   text: 'text-teal-700 dark:text-teal-300',     border: 'border-teal-500/40',   label: 'Movement Skill' },
  durability:              { hex: '#f59e0b', bg: 'bg-amber-500/15',  text: 'text-amber-700 dark:text-amber-300',   border: 'border-amber-500/40',  label: 'Durability' },
  combat_sport:            { hex: '#ec4899', bg: 'bg-pink-500/15',   text: 'text-pink-700 dark:text-pink-300',     border: 'border-pink-500/40',   label: 'Combat Sport' },
  rehab:                   { hex: '#84cc16', bg: 'bg-lime-500/15',   text: 'text-lime-700 dark:text-lime-300',     border: 'border-lime-500/40',   label: 'Rehab' },
}
```

Each entry carries a `label` — the badge component reads it, so modality display names are never re-derived from the ID at the call site.

> **Resolved 2026-07-30 (was FIX-1).** This map previously shipped `text-{c}-400 dark:text-{c}-300`, which was **inverted**: because `:root` is light (§3.1), the bare `-400` shade was what light mode rendered, on a `/15`-tinted white background — `text-red-400` (#f87171) on ≈#fce3e3 measures **2.27:1** against a WCAG AA floor of 4.5:1, at `text-[10px]`. The `dark:` half was brightening an already-passing dark mode while light mode went unaddressed. All 12 entries now use the `-700`/`-300` pairing shown above.

**The rule this encodes:** in a two-theme system, a semantic color needs a *pair* of shades pulling in opposite directions from their backgrounds — dark text on light, light text on dark. A single mid-shade cannot serve both, and no single shade in the `-400`/`-500` band clears AA on the light end (measurements in §8.8).

**Semantic grouping behind the colors:**
- Warm (red → orange → rose): strength modalities
- Cool (sky → cyan): aerobic/interval work
- Purple/violet: mixed/complex conditioning
- Green spectrum (emerald → teal → lime): recovery, skill, rehab
- Pink: combat/sport-specific
- Amber/yellow: power, durability

**Usage in a badge:**
```tsx
export function ModalityBadge({ modality, size = 'default' }) {
  const c = MODALITY_COLORS[modality]
  return (
    <span className={cn(
      'inline-flex items-center rounded-full border font-medium',
      size === 'sm' ? 'px-1.5 py-0.5 text-[10px]' : 'px-2 py-0.5 text-xs',
      c.bg, c.text, c.border
    )}>
      {c.label}
    </span>
  )
}
```

**Usage as a color bar (session card top stripe):**
```tsx
<div className="h-0.5 w-full" style={{ backgroundColor: MODALITY_COLORS[modality].hex }} />
```

**A standard's ladder is drawn in its modality's colour.** Every standard has a
`domain` that is a modality id (`test_standards.py` holds every one to it), and
`components/standards/StandardLadder.tsx` fills its rungs, up to the level the server
reached, in that modality's `hex`; `StandardLevelBadge` names the level in the same
modality's `bg`/`text`. A level has no colour of its own — position and the word carry
it (below entry · entry · intermediate · advanced · elite) — so it can never be read as
a pass/fail status; the §8.8 traffic light appears only where a package declares a
*target* level (met · partly met · below). Profile, Explore, Analytics ▸ Progress and
Blocks all draw this one component; until 2026-10-17 they used a flat accent, a status
green and (on the phone) purple/blue/green per level.

**A suggested result wears the ladder's colours, not a status.**
`components/standards/SuggestionRow.tsx` — a result a logged session suggests: the value,
`StandardLevelBadge`, "new best" / "was 7:45" / "corrects 7:32" in muted text, and
Save result · Correct · Not a test, in a `border-primary/30 bg-primary/5` panel like
`StandardChip`. On Profile ▸ Standards (*To confirm*), Today (`ResultsToConfirmCard`, and
inside `TestDayCard` for today's test) and under the test slot (`SessionSuggestion`).
"New best" is words, never a green.

### 8.2 Training Phase Colors

```typescript
// lib/phaseColors.ts — 11 entries keyed by TrainingPhase
const PHASE_COLORS = {
  base:        { hex: '#0ea5e9', bg: 'bg-sky-500/15',    text: 'text-sky-700 dark:text-sky-300',       label: 'Base'        },
  build:       { hex: '#f59e0b', bg: 'bg-amber-500/15',  text: 'text-amber-700 dark:text-amber-300',   label: 'Build'       },
  peak:        { hex: '#ef4444', bg: 'bg-red-500/15',    text: 'text-red-700 dark:text-red-300',       label: 'Peak'        },
  taper:       { hex: '#22c55e', bg: 'bg-green-500/15',  text: 'text-green-700 dark:text-green-300',   label: 'Taper'       },
  deload:      { hex: '#94a3b8', bg: 'bg-slate-500/15',  text: 'text-slate-700 dark:text-slate-300',   label: 'Deload'      },
  maintenance: { hex: '#a1a1aa', bg: 'bg-zinc-500/15',   text: 'text-zinc-700 dark:text-zinc-300',     label: 'Maintenance' },
  rehab:       { hex: '#84cc16', bg: 'bg-lime-500/15',   text: 'text-lime-700 dark:text-lime-300',     label: 'Rehab'       },
  post_op:     { hex: '#a855f7', bg: 'bg-purple-500/15', text: 'text-purple-700 dark:text-purple-300', label: 'Post-Op'     },
  active:      { hex: '#94a3b8', bg: 'bg-slate-500/15',  text: 'text-slate-700 dark:text-slate-300',   label: 'Active'      },
  transition:  { hex: '#8b5cf6', bg: 'bg-violet-500/15', text: 'text-violet-700 dark:text-violet-300', label: 'Transition'  },
  specific:    { hex: '#f97316', bg: 'bg-orange-500/15', text: 'text-orange-700 dark:text-orange-300', label: 'Specific'    },
}
```

`transition` and `specific` belong to Uphill Athlete's four-phase sequence (transition → base → specific → taper). They reuse the violet and orange hexes from `mixed_modal_conditioning` and `strength_endurance` — acceptable because phase and modality never render on the same mark.

> **Resolved 2026-07-30 (was FIX-1).** Same inverted pattern as §8.1, fixed the same way across all 11 entries.

**Intuitive mapping:** Blue = foundation, Amber = building heat, Red = peak intensity, Green = tapering down, Gray = recovery/maintenance.

`active` and `deload` intentionally share the same slate hex. `active` is a non-periodized fallback for programs with no phase structure; it should read as "no phase signal," which is exactly what neutral slate says.

### 8.3 Completion State (Emerald)

One colour owns "done" throughout the application: the `--done` token, emerald in every
theme, and no other meaning may use it (§8.12).

**The module** (`lib/completionColors.ts`):

```typescript
export const COMPLETION = {
  border:   'border-done/30',
  bg:       'bg-done/5',          // card/panel surface
  bgStrong: 'bg-done/10',         // interactive controls
  hover:    'hover:bg-done/20',
  text:     'text-done',
  css:      'var(--done)',        // charts, SVG, inline style
} as const

export const COMPLETION_SURFACE     = `${COMPLETION.border} ${COMPLETION.bg} ${COMPLETION.text}`
export const COMPLETION_INTERACTIVE = `${COMPLETION.border} ${COMPLETION.bgStrong} ${COMPLETION.text} ${COMPLETION.hover}`
```

Applied to: session cards, day headers, completion buttons, the "all done" state of Today,
week-complete banners, the done series of a chart. A component may write `text-done` or
`bg-done/10` directly; it may not write `emerald-` (the design test fails on it).

Two fill strengths, because the original inline copies had silently diverged: cards used
`/5`, interactive controls `/10`. Both are correct for their context, so the module names
them rather than flattening them.

**Completion is not "good".** Do not reach for `COMPLETION` to mean positive, on-track, or
passing — that is §8.8's axis, with its own token. Completion means the work is finished,
regardless of how it went. A session completed badly is still complete.

> **History.** Until 2026-07-30 the styles were inline at every call site with no `dark:`
> variant (`text-emerald-500` measured 2.33:1 in light mode); the module then carried
> `text-emerald-700 dark:text-emerald-300`. Since 2026-11-11 it is the token, because 136
> raw emerald classes had grown beside seven users of the module and emerald had come to
> mean done, going well, a trend up, a connected account and three data categories.

### 8.4 Fatigue Gradient

A five-step traffic-light gradient from fresh (green) to cooked (red), used in session notes:

```typescript
const FATIGUE_STYLES = {
  1: 'border-emerald-500 bg-emerald-500/10 text-emerald-500',  // Fresh
  2: 'border-green-500   bg-green-500/10   text-green-500',    // Light
  3: 'border-amber-500   bg-amber-500/10   text-amber-500',    // Moderate
  4: 'border-orange-500  bg-orange-500/10  text-orange-500',   // Heavy
  5: 'border-red-500     bg-red-500/10     text-red-500',      // Cooked
}
```

### 8.5 Exercise Category Colors

```typescript
const CATEGORY_COLORS = {
  barbell:    'text-red-400',
  kettlebell: 'text-orange-400',
  bodyweight: 'text-emerald-400',
  aerobic:    'text-sky-400',
  carries:    'text-amber-400',
  sandbag:    'text-yellow-600',
  mobility:   'text-teal-400',
  skill:      'text-violet-400',
  rehab:      'text-lime-400',
  gym_jones:  'text-pink-400',
}
```

### 8.6 Effort Level Dots

```typescript
const EFFORT_DOT = {
  low:    'bg-emerald-400',
  medium: 'bg-yellow-400',
  high:   'bg-orange-500',
  max:    'bg-red-500',
}
```

Used as small `size-2 rounded-full` indicators on exercise cards.

### 8.7 Heart-Rate Zone Colors

The five-zone Friel/Coggan model. Unlike modality and phase colors, these encode a *measured* quantity, so the ramp must read as ordered — cool at rest, hot at max — not as a set of categories:

```typescript
const ZONE_COLORS = [
  '#94a3b8', // Z1 — slate  · Recovery   (<60% max HR)
  '#38bdf8', // Z2 — sky    · Aerobic    (60–70%)
  '#fbbf24', // Z3 — amber  · Tempo      (70–80%)
  '#f97316', // Z4 — orange · Threshold  (80–90%)
  '#ef4444', // Z5 — red    · Max        (90%+)
]
```

Boundaries live in `lib/hrZones.ts` as `DEFAULT_ZONE_BOUNDARIES = [0.60, 0.70, 0.80, 0.90]`.

**Why these differ from modality colors:** Z2 is `#38bdf8` (sky-400) where `aerobic_base` is `#0ea5e9` (sky-500), and Z5 shares red with `max_strength`. Deliberate — a zone ramp needs even perceptual spacing across five steps, which a categorical palette does not provide. The two systems never co-occur on the same mark.

`lib/hrZones.ts` also owns the non-color half of the zone model: `parseZoneTarget()` (reads "Zone 2 — HR < 135 bpm" off a prescription), `isZoneCompliant()` (≥50% of session time in the prescribed zone), and `BANISTER_ZONE_WEIGHTS = [1.0, 1.5, 2.0, 3.0, 4.5]` for TRIMP.

> **Resolved 2026-07-30 (was FIX-4).** This ramp was previously triplicated verbatim across `HRTimeline`, `HRZoneChart`, and `GPSMap` — one copy even carried the comment "Must match HRZoneChart ZONE_META colors," which is the duplication admitting itself. It now lives once in `lib/hrZones.ts`.

**Canonical shape** — `ZONES` carries color *and* naming, with `ZONE_COLORS` / `ZONE_BG` derived from it:

```typescript
export const ZONES = [
  { key: 'z1', label: 'Z1', description: 'Recovery',  color: '#94a3b8', bg: 'rgba(148,163,184,0.06)' },
  // … z2–z5
] as const

export const ZONE_COLORS: readonly string[] = ZONES.map((z) => z.color)
export const ZONE_BG:     readonly string[] = ZONES.map((z) => z.bg)
```

`bg` is the faint band fill painted behind `HRTimeline`'s plot. Zone labels and descriptions are no longer re-derived per consumer.

### 8.8 Readiness Status

`lib/readiness.ts` computes a 0–100 score from four weighted components (resting HR, HRV, accumulated fatigue, sleep) and resolves it to one of three statuses. The green/amber/red style set lives in `lib/statusColors.ts`:

```typescript
export const STATUS_STYLES: Record<StatusLevel, StatusStyle> = {
  green:  { ring: 'ring-good/30', score: 'text-good', badge: 'bg-good/10 text-good border-good/30' },
  yellow: { ring: 'ring-warn/30', score: 'text-warn', badge: 'bg-warn/10 text-warn border-warn/30' },
  red:    { ring: 'ring-bad/30',  score: 'text-bad',  badge: 'bg-bad/10 text-bad border-bad/30'   },
}
```

`STATUS_TEXT`, `STATUS_FILL` (a bar or dot) and `STATUS_CSS` (`var(--good)` for a chart or
SVG) are the same three tokens for the other places a verdict is drawn (§8.12).

> **Resolved 2026-07-30 (was FIX-1).** This triplet was duplicated **verbatim** in `ReadinessWidget`, `DevelopmentWidget` and `ProgressionReviewCard` — identical `ring`/`score`/`badge` values in all three, differing only in `label`. Found while fixing the contrast bug; extracted at the same time.

**`label` deliberately stays with the consumer.** The *scale* is shared, the vocabulary is not: the same green means "Ready" on readiness, "On Track" on development, "Ahead" on progression. Each file keeps a local `STATUS_LABEL` map and imports only the styles. Pulling labels into the module would have forced one vocabulary onto three different questions.

Two things worth copying from this component:

1. **The score renders `text-4xl font-bold tabular-nums`.** `tabular-nums` is mandatory on any number that updates in place — without it the score jitters horizontally as digits change.
2. **The status is never color-only.** A text badge sits beside the number, and `ReadinessFlag` values (`elevated_rhr_3d`, `suppressed_hrv_3d`, `insufficient_sleep`, …) surface as written reasons. This is §1.6 done properly.


**The corrected rule.** The pairing shape is always:

```
text-{color}-{700|800} dark:text-{color}-300
```

The dark half is settled — `-300` clears every dark surface. **The light half is per-entry, and there is no single shade that works.** `-600` and lighter never clear 4.5:1. `-700` clears it for the darker hues (red, sky, violet, purple, slate, zinc). The *bright* hues — orange, amber, yellow, lime, green, emerald, teal, cyan, pink, rose — still fail at `-700` on a `/15` tint and need `-800`:

| | `-700` result | Shipped |
|---|---|---|
| `red`, `sky`, `violet`, `purple`, `slate`, `zinc` | passes | `-700` |
| `orange`, `amber`, `yellow`, `lime`, `green`, `emerald`, `teal`, `cyan`, `pink`, `rose` | **2.25–4.49:1** | `-800` |

Two things make this unintuitive, and both are why it must be measured rather than reasoned about:

1. **The tint strength matters.** `emerald-700` passes on completion's `/10` tint (5.05:1) but fails on modality's `/15` tint (4.31:1) — the heavier tint is more saturated, so it sits closer to the text. The same hue can legitimately need different shades in different systems.
2. **Zen is the binding constraint, not light.** Zen's `oklch(0.97 0.012 90)` background is a warm off-white slightly darker than pure white, so every tint composites darker over it. Several entries pass in Light and fail only in Zen.

**Do not hand-pick these.** `test/semanticContrast.test.ts` checks every entry of every system against all four themes, resolving classes against Tailwind's own palette and the app's own theme tokens. Add an entry, run `npm test`, and it will tell you the shade you need — see §8.10.

This applies to every semantic system in §8 — modality, phase, completion, fatigue, zone, status. The `-400`/`-500` shades are correct *only* as the dark-mode half.

### 8.9 Cross-Platform Color Parity

The `hex` values in §8.1 and §8.2 are **not web-only**, and since 2026-10-30 they are
not copied by hand either. Each modality's file (`data/commons/modalities/<id>.yaml`) and
each phase kind (`data/commons/phase_kinds.yaml`) carries a `display` block — label,
complication word (`short`), listing `order`, the one `color`, the web's Tailwind `tint`
and `text_shade`, and the modality's icon on the web (lucide), the phone and the watch
(SF Symbols). `tools/gen_client_vocab.py` writes `frontend/src/lib/gen/clientVocab.ts`
(read by `lib/modalityColors.ts`, `modalityIcons.ts`, `phaseColors.ts`, the builder's
`MODALITY_ORDER` and the authoring dialogs) and one `ClientVocab.swift` into each Apple
target folder (the phone's `ModalityStyle` / `PhaseStyle`, the widgets'
`WidgetModalityStyle`, the watch's `ModalityStyle`, the complications).

The same generator writes the equipment list (`data/commons/constraints/equipment.yaml` →
`lib/equipment.ts`, the builder's constraints form, the phone's `EquipmentItem` and Profile
sections, the four schemas' enums) and what each slot type logs
(`data/commons/outcome_fields.yaml` → `lib/outcomeFields.ts`, `SessionLogging.swift`).

**Rule:** change the commons and rerun the generator; never edit a generated file.
`test_client_vocab.py` fails when one is stale or a client names a modality table again.
§8.10's contrast guard still reads `MODALITY_COLORS` and `PHASE_COLORS`, now built from it.

### 8.10 The Contrast Guard

`test/semanticContrast.test.ts` is what keeps §8 honest. Run by `npm test` and by the pre-push hook's frontend area (GitHub runs no checks since 2026-10-26).

**What it checks.** Every entry of `MODALITY_COLORS`, `PHASE_COLORS`, `MOVEMENT_GROUP_COLORS` (§8.11), against all four themes — and the `--done`, `--good`, `--warn` and `--bad` tokens as text on the page, a card and their own tints (§8.12):

1. **Contrast ≥ 4.5:1** — composites the `/N` tint over that theme's `--background`, picks the light or dark half of the pair depending on the theme, and measures.
2. **Both halves declared** — a bare `text-*` and a `dark:text-*`. This is the structural half of the rule: a single mid-shade cannot serve both themes, so an entry missing one half is wrong even if it happens to pass numerically today.

3. **Action and done stay apart** — in each theme `--action` and `--done` are at least 55° of hue apart, the text on each fill (and on `--destructive`) clears 4.5:1, and `--done` reads at 3:1 on the page. Light's amber is 2.2:1 on white, which is why an action is a filled button with dark text and never amber text on the page.

**Why it reads from source rather than a table.** The palette comes from `node_modules/tailwindcss/theme.css` and the backgrounds from `src/styles/globals.css`. A hardcoded hex table would drift the moment Tailwind updated a shade or a theme changed its background — and drift silently, since the test would keep passing against stale values. Two self-checks assert the parsers actually matched something, so a regex that silently matches nothing fails loudly instead of passing everything.

**Adding a colour.** Add the entry, run `npm test`. A failure prints the measured ratio, the theme, and the exact class strings:

```
modality/power in "zen": 4.25:1 (need 4.5:1)
  text: text-yellow-700 dark:text-yellow-300
  bg:   bg-yellow-500/15
```

Bump the light half one step and re-run. Do not lower the threshold, and do not exempt a theme.

**Why this exists at all.** This bug class is invisible to every other gate — `tsc`, `vite build`, and `eslint` all pass on a badge at 2.3:1, and Tailwind emits no error for a nonsense variant chain like `dark:hover:text-x-700 dark:hover:text-x-300`. It only shows in a theme most development never opens. When the guard was first written it immediately found **14 entries** that a careful manual sweep had missed.


### 8.11 Movement Group Colors

Explore ▸ Movements colours a movement by the analytics group it counts toward
(`src/analytics/movement.ROLLUPS`), as an exercise is coloured by its category
(§8.5): the two pushes share orange the way two barbell lifts share red, and a
pattern outside every group is slate. One module, `lib/movementColors.ts`
(`MOVEMENT_GROUP_COLORS`, `movementColor(rollup)`), in the §8.1 shape:

| Group | hex | | Group | hex |
|---|---|---|---|---|
| push | `#f97316` orange | | locomotion | `#0ea5e9` sky |
| pull | `#3b82f6` blue | | rotation | `#8b5cf6` violet |
| hinge | `#eab308` yellow | | isometric | `#14b8a6` teal |
| squat | `#10b981` emerald | | ballistic | `#ef4444` red |
| carry | `#d97706` amber | | olympic | `#ec4899` pink |
| *other* | `#94a3b8` slate | | | |

Web only: the phone has no Explore, so nothing mirrors it (§8.9). It shares hues
with the modality palette; the two never sit on one mark — a lineage pill is one
level's entity, drawn in that level's colour.

**Every Explore level has one colour, from one place** (`lib/exploreColors.ts` and
the modules it reads), used by its landing cards, its detail header and its
lineage pills (§13.8): a philosophy in its first bias's modality colour, a
framework in its philosophy's, a modality in its own (§8.1), an archetype and an
exercise by category (`ARCH_CAT_COLORS`, `EX_CATEGORY_COLORS`, with the landings'
fallbacks), a movement by group.

### 8.12 Done, Verdicts and Data Hues

Emerald used to mean seven things. Each colour now has one job and one home:

| It says | Written as | Home |
|---|---|---|
| Do this | `primary` / `--action` | the theme |
| Finished | `text-done`, `bg-done/10`, `COMPLETION` | `--done`; `lib/completionColors.ts` (§8.3) |
| Going well · watch it · off | `text-good`, `text-warn`, `text-bad`, `STATUS_*` | `--good`, `--warn`, `--bad`; `lib/statusColors.ts` (§8.8) |
| Remove this, it failed | `destructive` | the theme |
| Which one it is — a modality, phase, zone, movement group | the module's lookup | `modalityColors`, `phaseColors`, `hrZones`, `movementColors` (§8.1, §8.2, §8.7, §8.11) |
| Any other data — a series, a scale step, a category, a brand | a named constant | `lib/dataColors.ts` |

**The tokens** (`styles/globals.css`, exposed to Tailwind as `--color-done`, `--color-good`,
`--color-warn`, `--color-bad`). Light and Zen share one dark set; Dark and Military one
light set. Each is text, so each clears 4.5:1 on the page, on a card and on its own `/5`,
`/10` and `/15` tint in all four themes — `semanticContrast.test.ts` computes it from the
CSS, so a retuned theme fails there. A component therefore never writes a `dark:` pair for
them.

- `--warn` is not the action amber. In Dark the primary is amber; a warning is a paler
  yellow (hue 92 against the primary's 70) and never fills a button.
- `--bad` is a verdict, `destructive` an action. A missed week is `text-bad`; Delete is
  `variant="destructive"`.
- `--good` is green, `--done` emerald: neighbours on purpose (both read "nothing to do"),
  never on the same mark.

**`lib/dataColors.ts`** holds what the specific modules do not: `SERIES` (a chart's named
lines), `LOAD_STEPS`, `EFFORT_HEX`, `RECOVERY_COST_HEX`, `TIER_HEX`, `VOLUME_HEX`, `ROUTE`,
`SOURCE_MODE_HEX`, `BRAND` (Strava's orange is Strava's), the neutral and fallback greys,
and the class maps `EXERCISE_CATEGORY_TEXT`, `FATIGUE_STEP`, `SCALE_BADGE`, `KPI_TEXT`. A
green that is a scale's low end lives here under the scale's name; the design test allows
`emerald-` and `green-` in this file and `movementColors.ts` only.

**A component writes no hex.** A theme colour in a chart or SVG is `var(--border)`,
`var(--muted-foreground)`, `COMPLETION.css`, `STATUS_CSS.green`; a data colour is imported
by name. `designRules.test.ts` fails on a hex literal outside the colour modules,
`lib/hrZones.ts`, `lib/themes.ts`, `lib/developmentShaping.ts`, `lib/gen/` and the Dev Lab.

**Never alone.** A verdict's colour sits beside its word or number: the band dot beside
"On track", the adherence bar beside "86%", the badge with its label (§1.6).

**Not converted.** About 150 `amber-` / `red-` / `orange-` / `yellow-` classes remain in
components where the colour is a notice, an injury or a heat step rather than one of the
three verdicts. Only emerald and green are banned; each of those sites clears AA by its own
`-700 dark:-300` pair. Moving them to tokens is page-pass work, a site at a time.

**A notice is a verdict too.** "Needs attention" — a stale program, a lapsed connection, a
constraint that held something back — is `text-warn` on `border-warn/30 bg-warn/5`; a failure
is `text-bad` on `border-bad/30 bg-bad/5`. No component writes `amber-700 dark:amber-300`:
the token is already each theme's own. A warm hue that is *data* has a name in
`lib/dataColors.ts` — `METRIC_ICON` gives a recorded workout's figures (heart rate, effort,
calories, distance, descent) one hue an icon, the quantity and never a judgement of it.

---

## 9. Motion & Animation

### 9.0 One File Writes Motion

`frontend/src/lib/motion.ts` is the only file that writes a duration, an easing or a
spring; `test/designRules.test.ts` fails on one anywhere else. A component picks a preset
by what the motion is *for*. The names and the feel are the phone's (`AppAnimation`,
`ios/docs/design-system.md` §7), so a card settles the same way on both clients.

| Preset | For | Value |
|---|---|---|
| `springStandard` | most state changes: a card settling, a detail opening | spring, 0.45 s, bounce 0.18 |
| `springSnappy` | small answers: a press, a toggle, a check | spring, 0.35 s, bounce 0.14 |
| `layoutChange` | size and position: a row expanding, a panel opening, a reorder | spring, 0.5 s, bounce 0.12 |
| `crossfade` | content swapping in place; what a spring becomes under Reduce Motion | 0.2 s, ease-in-out |
| `chartEntry` | a chart or bar drawing once — data never overshoots | spring, 0.7 s, no bounce |
| `pageEnter` / `pageExit` | a page, a block, a list item arriving / leaving | 250 ms standard / 150 ms exit |

Built on them, spread onto a motion element: `pageMotion` and `fadeMotion` (through
`<Page>`), `riseIn(index, density)`, `swapMotion`, `nudgeIn`, `floatMotion`, `fadeIn`,
`collapseMotion`, `panelMotion(width)`, `pressMotion`, `tickMotion`; as variants,
`staggerVariants(density)` and `stepVariants(direction)`. If none fits, add one there,
named for its job — not a number at the call site.

CSS has the same vocabulary (`styles/globals.css`): `--motion-fast` 150 ms, `--motion-base`
250 ms, `--motion-slow` 400 ms, written `duration-(--motion-base)`; `ease-standard`
(decelerate into place) and `ease-exit` (accelerate away). A bare `transition-colors`
already takes `--motion-fast` and the standard curve, so most classes need no duration at
all. Sheets open in `--motion-base` and close in `--motion-fast`, as pages do.

The code samples in §9.2–§9.7 show the shape of each motion; the numbers in them are the
presets' and are not typed at a call site.

### 9.1 Page Transitions (Universal)

Every routed page's root is `<Page>` (`components/layout/Page.tsx`), which carries the
transition — rise 16 px and fade in over 250 ms, leave upward 8 px in 150 ms. A screen that
is only waiting takes `<Page enter="fade">`. A page never writes `initial` / `animate` /
`exit` on its root.

```tsx
export function Explore() {
  return (
    <Page className="flex h-full flex-col">
      …
    </Page>
  )
}
```

`RootLayout` keys the outlet by path, which is what makes the exit run:

```tsx
const { pathname } = useLocation()
const outlet = useOutlet()

<AnimatePresence mode="wait">
  <div key={pathname} className="contents">{outlet}</div>
</AnimatePresence>
```

Until 2026-11-11 `AnimatePresence` wrapped a bare `<Outlet />`: with no key it never saw a
child leave, so the exit every page declared never played and the next page appeared over
a hard cut. The query is not part of the key — `?tab=` changes a page, it does not replace
it.

### 9.2 Staggered List Entry

When a list appears, items enter sequentially rather than all at once. The delay is proportional to the list density.

```typescript
// Dense lists (exercises, catalog items: many items, small delay)
delay: index * 0.03,  duration: 0.2

// Medium lists (days of the week, goals: ~5-10 items)
delay: index * 0.04,  duration: 0.2

// Sparse lists (philosophy cards, goals grid: few, more visible items)
staggerChildren: 0.06,  duration: 0.25
```

**Implementation with variants (preferred for grids):**
```typescript
const containerVariants = {
  animate: { transition: { staggerChildren: 0.04 } }
}
const itemVariants = {
  initial: { opacity: 0, y: 8 },
  animate: { opacity: 1, y: 0, transition: { duration: 0.2 } }
}

// Usage
<motion.div variants={containerVariants} initial="initial" animate="animate">
  {items.map(item => (
    <motion.div key={item.id} variants={itemVariants}>
      ...
    </motion.div>
  ))}
</motion.div>
```

**Implementation with index delay (preferred for fixed sequences):**
```tsx
// DayColumn — days always appear left to right
<motion.div
  initial={{ opacity: 0, y: 8 }}
  animate={{ opacity: 1, y: 0, transition: { delay: dayIndex * 0.04, duration: 0.2 } }}
/>
```

### 9.3 Card Interactions

**Standard (session cards, exercise cards):**
```tsx
<motion.button
  whileHover={{ scale: 1.02 }}
  whileTap={{ scale: 0.98 }}
>
```

**Premium (goal selection cards — spring physics for elevated feel):**
```tsx
<motion.div
  whileHover={{ scale: 1.02, y: -2 }}
  transition={{ type: 'spring', stiffness: 300, damping: 20 }}
>
```

Spring physics (`type: 'spring'`) adds subtle bounce. Use only for high-stakes selections (goal cards) where you want to communicate importance. Regular cards use default easing.

### 9.4 Panel Slide-In

The dashboard right panel slides in from the side when a day is selected:

```tsx
<AnimatePresence mode="wait">
  {selectedDay && (
    <motion.div
      initial={{ width: 0 }}
      animate={{ width: 420, transition: { duration: 0.25, ease: 'easeInOut' } }}
      exit={{ width: 0, transition: { duration: 0.25, ease: 'easeInOut' } }}
      className="overflow-hidden shrink-0"
    >
      <div className="w-[420px]">
        <DayWorkoutPanel ... />
      </div>
    </motion.div>
  )}
</AnimatePresence>
```

The inner div has a fixed width; the outer div animates from 0 to that width, creating a clean slide. Without the inner fixed-width div, content would reflow during the animation.

### 9.5 Directional Step Navigation

The program builder wizard uses direction-aware transitions:

```typescript
function getStepVariants(direction: 'forward' | 'backward') {
  return {
    enter:  { x: direction === 'forward' ? 60 : -60, opacity: 0 },
    center: { x: 0, opacity: 1, transition: { duration: 0.28, ease: [0.25, 0.1, 0.25, 1] } },
    exit:   { x: direction === 'forward' ? -60 : 60, opacity: 0, transition: { duration: 0.18 } },
  }
}
```

Forward: new step slides in from right, old step exits left.
Backward: new step slides in from left, old step exits right.
Custom easing: `[0.25, 0.1, 0.25, 1]` is a cubic-bezier that feels snappier than ease-in-out.

### 9.6 Expand/Collapse (Height Animation)

```tsx
<AnimatePresence>
  {isExpanded && (
    <motion.div
      initial={{ opacity: 0, height: 0 }}
      animate={{ opacity: 1, height: 'auto' }}
      exit={{ opacity: 0, height: 0 }}
      transition={{ duration: 0.18 }}
      className="overflow-hidden"
    >
      {/* content */}
    </motion.div>
  )}
</AnimatePresence>
```

`overflow-hidden` is essential — without it, content is visible outside the collapsing boundary. `height: 'auto'` works in Framer Motion (it measures the natural height).

### 9.7 Set Completion Micro-interaction

The fastest animation in the system — must feel instant:

```tsx
<motion.button
  whileTap={{ scale: 1.3 }}
  animate={{ backgroundColor: done ? 'var(--color-primary)' : undefined }}
  transition={{ duration: 0.15 }}
>
  {setNumber}
</motion.button>
```

Scale 1.3 on tap gives strong tactile feedback. 0.15s color transition is fast enough to feel immediate.

### 9.8 Loading State (Skeleton)

```tsx
// Component loading
<div className="space-y-3 animate-pulse">
  <div className="h-4 rounded-md bg-muted w-2/3" />
  <div className="h-3 rounded-md bg-muted w-full" />
  <div className="h-3 rounded-md bg-muted w-1/2" />
</div>

// Inline spinner
<Loader2 className="size-4 animate-spin text-muted-foreground" />

// Custom spinner (no Lucide dependency)
<div className="size-4 animate-spin rounded-full border-2 border-primary border-t-transparent" />
```

Skeleton widths (2/3, full, 1/2) simulate text line lengths. Multiple lines at different widths look more natural than identical widths.

**Branded loader — `components/shared/DumbbellLoader.tsx`.** For full-page waits where a generic spinner feels cheap (currently the Dashboard's program load), the app draws the Lucide `Dumbbell` glyph at rest and animates a highlight tracing its outline. Construction:

- The five real Lucide paths render dim as a static base, so the icon is pixel-identical to the icon used everywhere else.
- A separate single **closed** contour path carries the traveling highlight — one continuous path is required because `pathOffset` cannot animate across a multi-path shape.

**When to reach for it:** one per view, on waits over ~400ms, where the user has nothing else to look at. Everywhere else use skeletons — a skeleton communicates *what is coming*, a loader only communicates *that something is coming*. Do not add a second branded loader; if a new one seems necessary, the wait is probably a skeleton case.

### 9.9 Timing Reference

| Use case | Preset or token | Value |
|---|---|---|
| Page, block or list item entering | `pageEnter` | 250 ms, standard curve |
| Page, block or list item leaving | `pageExit` | 150 ms, exit curve |
| Sheet / dialog open · close | `--motion-base` · `--motion-fast` | 250 ms · 150 ms |
| Hover and colour changes | the default transition | 150 ms, standard curve |
| Collapse / expand, side panel, reorder | `layoutChange` | spring 0.5 s |
| Press, tick, toggle | `springSnappy` | spring 0.35 s |
| Step wizard | `stepVariants` | `pageEnter` / `pageExit`, ±60 px |
| Stagger | `stagger(index, density)` | 30 / 40 / 60 ms an item, the first eight |
| Chart entry | `chartEntry` | spring 0.7 s, no bounce (Recharts: phase 4) |

### 9.10 Reduced Motion

> **Resolved 2026-07-30 (was FIX-2).** The app previously had no reduced-motion handling at all — every animation in §9 played at full amplitude for users who had asked their OS to stop them. `MotionConfig` now wraps the tree in `src/App.tsx`, and `DumbbellLoader` gates its loop explicitly.

**One provider at the app root covers the Framer Motion surface** (`src/App.tsx`):

```tsx
import { MotionConfig } from 'framer-motion'

<MotionConfig reducedMotion="user">
  {/* app */}
</MotionConfig>
```

`reducedMotion="user"` reads `prefers-reduced-motion` and disables *transform and layout* animations — `x`, `y`, `scale`, `rotate`, `height` — while letting `opacity` and `backgroundColor` through. That is the correct split for this design system: §9.1 page transitions degrade to clean cross-fades, §9.7's set-completion still flashes its color confirmation, and §9.6's expand/collapse snaps instead of sliding. Orientation and feedback survive; only the movement stops.

**CSS is covered by one block** (`styles/globals.css`, since 2026-11-11): under `prefers-reduced-motion: reduce` the tw-animate enter and exit travel (`--tw-enter-*`, `--tw-exit-*`) is zeroed, so sheets, dialogs and popovers fade where they slid or zoomed; CSS transitions keep colour, opacity and shadow and drop size and position; `animate-pulse` stops. A new sheet or popover is covered without doing anything.

**What neither covers** — handle these individually:

| Not covered | Why | Handling |
|---|---|---|
| `animate-spin` spinners | Tailwind CSS keyframes | acceptable — conveys liveness, no translation |
| `DumbbellLoader` | `pathOffset` is an SVG *attribute* animation, not a transform | ✅ done — gated on `useReducedMotion()`, falls back to the static glyph at `opacity 0.6` |
| Recharts entry animations | library-internal | still open — roadmap 19 phase 4 (`lib/chartMotion.ts`) |

The `DumbbellLoader` case is the general lesson: **`reducedMotion="user"` only suppresses transform and layout values.** Anything animating an SVG attribute, a gradient stop, or a CSS keyframe needs its own `useReducedMotion()` gate.

**Rule for new motion:** if an animation moves an element more than a few pixels, it must have a reduced-motion answer. "It's subtle" is not an exemption — vestibular triggers are not proportional to how subtle the author thinks the motion is.

---

## 10. Interaction Patterns

### 10.1 Hover Conventions

**Clickable cards:**
```tsx
className="... hover:border-primary/50 hover:shadow-sm transition-shadow"
```

**Ghost/nav items:**
```tsx
className="... hover:bg-accent hover:text-accent-foreground transition-colors"
```

**Muted text that becomes interactive:**
```tsx
className="text-muted-foreground hover:text-foreground transition-colors"
```

**Rule:** Hover states use `transition-colors` (not `transition-all`) for performance. Only use `transition-all` when multiple properties (border + shadow) need to change simultaneously.

### 10.2 Drag and Drop

Built with `@dnd-kit/core`. Pattern:

```tsx
// Context wraps the droppable/draggable area
<DndContext onDragStart={handleDragStart} onDragEnd={handleDragEnd} onDragCancel={handleCancel}>

  {/* Droppable container */}
  <div ref={setNodeRef} className={cn(
    'transition-colors',
    isOver && 'border-primary/60 bg-primary/5 ring-1 ring-primary/20'
  )}>

    {/* Draggable item */}
    <div
      ref={setNodeRef}
      style={transform ? { transform: CSS.Transform.toString(transform) } : undefined}
      className={cn(isDragging && 'opacity-30')}
    >
      {/* Drag handle (hidden until hover) */}
      <div
        {...attributes} {...listeners}
        className="opacity-0 group-hover/card:opacity-50 hover:!opacity-100 transition-opacity cursor-grab"
      >
        <GripVertical className="size-3.5" />
      </div>
    </div>
  </div>

  {/* Visual ghost during drag */}
  <DragOverlay dropAnimation={null}>
    {activeItem && (
      <div className="rotate-1 shadow-xl ring-2 ring-primary/40 opacity-95 rounded-lg">
        <SessionCard ... />
      </div>
    )}
  </DragOverlay>

</DndContext>
```

**Design details:**
- Original item becomes 30% opacity while dragging (ghost effect)
- Drag overlay rotates 1 degree and gets a ring highlight
- Drop zones get a primary-colored ring when hovered
- `dropAnimation={null}` — instant snap on drop (no animation back)
- Drag handle shows on hover (`group-hover`) with `cursor-grab`

### 10.3 Toggle / Completion Buttons

State-switching buttons use visual inversion to show current state clearly:

```tsx
// Incomplete → primary action
// Complete → semantic success color
<button className={cn(
  'w-full flex items-center justify-center gap-2 h-10 rounded-lg text-sm font-medium transition-colors',
  isComplete
    ? 'bg-emerald-500/10 text-emerald-500 border border-emerald-500/30 hover:bg-emerald-500/20'
    : 'bg-primary text-primary-foreground hover:bg-primary/90'
)}>
  {isComplete
    ? <><CheckCircle2 className="size-4" /> Completed — tap to undo</>
    : <><Circle className="size-4" /> Mark Session Complete</>
  }
</button>
```

**The "undo" label** is important — it tells the user the action is reversible. Always include it on toggleable completion buttons.

### 10.4 Search with Live Filtering

No debounce for small lists (< 50 items). Immediate filter on every keystroke:

```tsx
const filtered = useMemo(() => {
  const q = searchQuery.toLowerCase()
  return items
    .filter(item => !q || item.name.toLowerCase().includes(q))
    .sort((a, b) => a.name.localeCompare(b.name))
}, [items, searchQuery])
```

`useMemo` prevents re-running the filter on every render. `autoFocus` on the input when the panel opens.

For larger lists (> 50), debounce with 250ms.

---

## 11. State Variations

### 11.1 The Five States Every Component Needs

1. **Default** — resting state
2. **Hover** — `hover:` prefix, usually border/shadow change
3. **Active/Selected** — distinct from hover; persists after interaction
4. **Disabled** — `disabled:opacity-50 disabled:pointer-events-none`
5. **Complete/Success** — emerald palette (for completion-tracking components)

### 11.2 Three States Before Content

A screen that reads from the server is in one of four states, and `loadPhase(hasContent,
isLoading, error)` (`components/shared/states/loadPhase.ts`) says which — the phone's
`AppLoadPhase.resolve`:

| State | When | Component |
|---|---|---|
| Loading | nothing on screen yet, the request is out | `<LoadingState shape="cards \| grid \| list \| chart \| lines \| block \| tiles">` — skeletons in the shape of what is coming, `role="status"`, a spoken `label` |
| Failed | nothing on screen, the request failed | `<FailedState title error onRetry>` — "Could not load …", the message, **Try again** |
| Empty | the request answered with nothing | `<EmptyState>` — always with the way forward (`action`) |
| Content | anything to show | the content. A reload never replaces it; a reload that failed is `<ErrorBanner title="Could not refresh …" onRetry>` above it |

**Content wins.** Once something is on screen neither a refetch nor its failure takes it
away. Failed is not Empty: Program and Today used to offer "Build a program" when the load
had failed, and a workout that could not be fetched read "Workout not found".

`<QueryState query={…}>` (`states/QueryState.tsx`) lays the four out around a TanStack
query (`refetch` is the retry). A page with several queries calls the pieces itself.
`components/layout/RouteErrorBoundary.tsx` wraps the outlet: a page that throws shows
`FailedState` with Reload, and the sidebar stays.

**Running actions** are not a loading screen. A button that is working holds `<Spinner>`
(`ui/spinner.tsx`); a sentence that says what is running is `<Working>` ("Checking whether
this changes your program…"). These are the only spinners.

**The dashed border** means *absent or optional*, never "this list is empty": a rest day,
an unfilled slot, a drop target, an integration that is not configured. The files that
draw one are listed in the design test; a new one fails it. A zero-data view is
`<EmptyState>`; if it needs something the component cannot express, extend the component.

Held by `test/designRules.test.ts` (*three states before content*): `animate-spin` only in
`ui/spinner.tsx`, `animate-pulse` only in `ui/skeleton.tsx`, no "Loading…" text, no bare
`error.message` in a page, `border-dashed` only in the listed files; `loadPhase.test.ts`.

### 11.3 A Failed Action

An action that fails (generate, save, sync) says so where it was taken, with
`<ErrorBanner error title>`; the button that was pressed is the retry.

### 11.4 Selected vs. Complete

These are intentionally distinct:

| State | Color | Use |
|---|---|---|
| Selected/active | `primary` (amber) | Currently viewing, currently selected |
| Complete/done | `emerald` | Work finished, not necessarily viewing |
| Today | `primary` bg | Calendar: today's date |
| Today + complete | `emerald` | Calendar: today's session done |

### 11.5 Every Action Answers

Pressing something is answered **where it was pressed**, within the frame:

- **Pending.** `<Button loading={mutation.isPending}>`: the spinner takes the icon's place,
  the button is disabled and `aria-busy`, and **the label does not change** — "Save" stays
  "Save", so the button keeps its width and the eye its place. No "Saving…".
- **Done.** The thing itself changes: the row leaves, the value updates, the mark turns to
  done (§11.8). A line of `role="status"` text ("Applied") where nothing else would show it.
  Never a toast.
- **Failed.** §11.3: an `ErrorBanner` beside the button; the button is the retry.
- **At once, when the answer is known.** Deleting a result and deciding a suggestion change
  the cache in `onMutate` and put it back in `onError` (`api/standards.ts`); the program
  store has always worked this way. A write whose answer the server computes (a logged
  result's level) waits for it, with the button loading.

### 11.6 Undo, Confirm and the Toast

A removal that can be put back **does not ask**: it happens, and `toast.undo("Workout
removed", { undo, commit })` offers the way back for six seconds. With `commit` the server
is told only when the window closes (or the page is left); without it the write is already
made and `undo` reverses it (an added session: removed, then added again at its own
index). The program's saves go one at a time (`programStore.persistProgram`), each on the
revision the one before left, so an Undo pressed at once is not refused as stale.

An action that cannot be undone from here — disconnecting an account, replacing a program,
removing a session, signing out, deleting the account (Settings ▸ Account) —
asks through `<ConfirmDialog>`: the title is the question, the description says what stops
and what stays, the confirm button carries the verb.

**A dialog asked for from a "…" menu opens after the menu has closed** — on the menu
content's `onCloseAutoFocus`, the item only noting what was chosen (`WeekOverview`'s
Remove). The menu and the dialog come from Radix packages that each keep their own record of
the body's `pointer-events`; opened while the menu was still up, the dialog recorded the
menu's `none` as the page's own and restored it on closing, and nothing could be clicked
until a reload.

The toast (`lib/toast.ts`, the only importer of sonner) has **two uses** and no others:

| Use | When |
|---|---|
| `toast.undo` | The row that was removed is gone, so it cannot carry its own Undo |
| `toast.failed` | A write made in the background failed — an optimistic change rolled back, a removal already off screen |

Not for success ("Saved!"), not for a failure whose button is still on screen, not for
information. A change the server may refuse for what was typed is not optimistic: a
corrected suggestion waits, and a refusal is said in its row with the typed value kept. `window.confirm` and `alert` are not used.

### 11.7 Said Once

A change the eye catches is silent to a screen reader. `announce("…")` (`lib/announce.ts`)
puts one sentence in the page's polite live region (`LiveRegion`, mounted once in `App`):
a session marked complete, a removal and its undo. Not for what already speaks — a
`role="status"` line, an `ErrorBanner` (`role="alert"`), a toast.

### 11.8 The Completion Moment

Completing a session is the one action the app celebrates, and it does so quietly:
`<DoneMark done>` scales the check in with `springStandard` where the athlete pressed, the
card's border and fill move to done in the same beat, and the day's header gains its check.
It plays only for a change — what was already done when the screen opened is simply done —
and undoing it is the same button, without ceremony.

### 11.9 What Changed

Motion's third job (§1.7) is to show what changed and where it came from. Five components
carry it (`components/motion/`); a screen uses them and writes no `initial` / `animate` /
`exit` of its own.

| Component | When | What it does |
|---|---|---|
| `RollingNumber` | A number that changes while it is looked at: done of due, readiness, a total under a period switch | The old value rolls out and the new one in — up when it grew, down when it fell (`order` decides for text like "3 of 5"). Not on first paint. A number that is simply there is plain text |
| `TabPanels` | The body under a page's `SubTabs`, when the body is only the panels | The leaving panel fades, the arriving one comes from the side the pill moved to. `role="tabpanel"`, labelled by its tab |
| `Collapse` | A block that opens under its trigger | Height and opacity; the rows below move with it. The trigger carries `aria-expanded` |
| `PresenceList` | Rows that arrive or leave while the list is on screen | The arriving row opens, the leaving one closes, the rest slide to their places (`layout`) |
| `Stagger` | A list or grid arriving with its page | Children rise in order (`riseIn`), capped so a long list does not make the last row wait |

Under Reduce Motion each keeps its fade and drops its movement (§9.10) — none needs a
branch of its own. Program and Preview keep a plain body under their tabs: the calendar
scrolls to its week as it mounts, which a waiting exit would delay.

### 11.10 Nothing Behind Hover

A phone has no hover and a keyboard has no pointer. Whatever a screen can do is visible
on it and reachable by Tab.

**A control is a button or a link.** A `div` with `onClick` cannot be focused, does not
answer Space or Enter and is not announced. A card that opens something *and* holds
controls takes one stretched button under its content — `absolute inset-0`, an
`aria-label` saying what opens — with the content `pointer-events-none` above it and each
inner control `relative`. No `stopPropagation`: the controls are siblings, not children,
of the button (`WeekOverview`'s `SessionCard`, `WorkoutRow`).

**Nothing waits for a hover.** The week grid's complete toggle is always there (on
touch it keeps the card's right corner and the menu takes the left, so their 44 px
targets never share a tap; the drag handle is left to the menu's *Move to*). What a
row can do beyond its first action is in its "…" menu (`ui/dropdown-menu`): Open · Mark
complete · Move to a day · Remove. Only a pointer's shortcut for something the menu also does may
wait — the drag handle — and it takes the class `reveal` inside a `reveal-host`, which
shows it on hover, on focus within the row, and always where there is no hover.

**Focus, press and target, once** (`styles/globals.css`). `:focus-visible` draws a 2 px
ring in `--ring`, offset 2 px, on anything focusable; a component replaces it only with a
`focus-visible:` style of its own on the same element, never with a bare `outline-none`.
A button dims as it is pressed. Under `pointer: coarse` every button has a 44 px
hit area, by a centred `::after` when the drawn control is smaller.

**A button explains itself through `<Tip>`** (`components/shared/Tip.tsx`), not `title`: it
opens after 400 ms, at once when moving from one to the next, on focus as on hover, and
shows the shortcut (`keys="g p"`). An icon-only button keeps its `aria-label`; the tip is
for the eyes. A control that is unavailable stays focusable with `aria-disabled` so its
tip can say why.

**A drag has a keyboard and a menu.** The week grid's handle takes Space to pick up, the
arrow keys to move a day (`lib/dndKeyboard.ts`), Space to drop and Escape to cancel, each
step announced; the same move is *Move to* in the card's menu, which is what touch uses.
Only a session that is not done or linked and is today or later moves, and only to today
or later (`lib/programEdits.moveTargets`): any other has no handle and no *Move to*, and a
drop on a day behind the athlete leaves it where it was. Another week is one menu item —
"Next week" (its Monday) or "Week before" (its first day still ahead) under the week's own
days — and the session is moved on from there. Today's two grids share one drag
(`WeekDndScope`; a grid alone makes its own), so a session is dropped on a day of next week
or pulled back into this one; while it is in the air only the days it may land on take a
drop, for the pointer and the arrow keys alike.

**A session is added from the day's header.** Every day from today on, in both of Today's
grids, has a "+" at the right of its header (`Tip` "Add a session") that opens
`ReplaceSessionSheet` in add mode. A rest day ahead is a button too: on hover or focus its
battery becomes a plus — a pointer's shortcut for the header's "+", which is always there.

**Log ▸ Linking is session by session, with no drag** (since 2026-12-03, as the phone's
since 2026-11-26; `components/log/LinkingTab.tsx`, rows from `lib/linking.ts`:
`sessionRows`, `sessionDays`, `linkCandidates` — the phone's `Linking.rows`, `visible`,
`candidates`; change both). It is Log's first section and the one `/log` opens on. One card
per day **that has a planned session**, a row per session, the session first: the workout
linked to it (a check, Change… and Unlink), the one suggested for it (Link · Not this ·
Other…), or Link workout…. A workout is never a row of its own, so a day whose session has
its recording shows no other workout of that day; Change…, Other… and Link workout… open a
dialog of that day's other workouts (one linked elsewhere says so), then the unlinked ones
of the week either side, and picking one sets aside the workout the session held. "To link"
is a day with a suggestion, or an open session beside a recorded workout (`dayToLink`); a
session nobody recorded is not a task. Every action is a visible button and every link and
unlink is announced.

**Shortcuts** (`lib/shortcuts.ts`, one table). `g` then `t` `p` `a` `l` `e` `u` `s` goes to
a section, `[` and `]` change the week, `?` lists them all. They never fire while typing
or while a dialog, sheet, menu or a select's list is open (`OWNS_KEYBOARD`). A new shortcut is a row in that table — the
list, the sidebar's tooltips and the handler read it.

**Back returns to where you were** (`lib/useScrollRestore.ts`). A page's scroller keeps
its place per history entry: Back lands on the row that was left, a fresh visit starts at
the top. `TabPanels` carries it for every tabbed page; Today, Program, Session detail and
the builder take the hook themselves; `ScrollPanel` is the hook for a tab's or topic's
own body. A replace is the same place under a new history key, so `ScrollPanel` carries
the position across it (a sheet writing `?standard=`), and an in-page back button that
replaces names the entry it returns to (`state.scrollFrom`, Explore).

**The page leaving keeps its own address.** `RootLayout`'s `HeldLocation` gives a page on
its way out the location it was shown at, so it does not read the next page's path and
query while it fades.

---

## 12. Data Visualization

### 12.1 Chart Library: Recharts

All charts use Recharts with minimal configuration. Custom components handle wrapper sizing and tooltips. Geospatial views are the exception — see §12.9.

**Responsive container pattern:**
```tsx
<ResponsiveContainer width="100%" height={180}>
  <BarChart data={data} margin={{ top: 8, right: 8, bottom: 0, left: 0 }}>
    ...
  </BarChart>
</ResponsiveContainer>
```

**Entry.** Every chart draws once, in `chartEntry`'s time (700 ms), decelerating with no
bounce — data never overshoots — and not at all under Reduce Motion, which Recharts does not
read by itself. One hook says it (`lib/chartMotion.ts`); a series spreads it first and writes
no `isAnimationActive`, `animationDuration` or `animationBegin` of its own:

```tsx
const drawIn = useChartEntry()
…
<Line {...drawIn} dataKey="value" … />
```

Before 2026-11-11 there were three regimes: the library's 1500 ms default, two donuts with
their own delay and duration, and eight series switched off outright.

### 12.1.1 Chart Inventory

Visualization is now the largest single surface in the app — **18 files** render Recharts, plus two map components. This section previously documented four of them. Full inventory:

| Component | Form | Color source |
|---|---|---|
| `dashboard/ModalityDonut` | donut (§12.2) | modality hex |
| `dashboard/VolumeBar` | stacked bar (§12.3) | modality hex |
| `dashboard/AdherenceWidget` | bar | status colour per week |
| `program/ProgramOverview` | phase timeline (§12.5) | phase hex |
| `program/PhaseChanges` (`PhaseMatrix`) | archetype × phase table, cells tinted by frequency | modality hex rows, phase hex headers |
| `analytics/ProgressChart` | the Progress tab's one chart: done (solid) against prescribed or expected (dashed) on a date axis, deload shaded, today ruled | emerald done, indigo planned |
| `analytics/IntensitySplit` | stacked bar | zone ramp |
| `bio/PMCChart` | dual-axis line + bar (§12.7) | fixed 3-series |
| `bio/SleepStageChart` | stacked bar (§12.6) | sleep-stage set |
| `bio/HRZoneChart` | horizontal bar | zone ramp (§8.7) |
| `bio/ZonePlanComparison` | planned outline + recorded fill per zone | zone ramp (§8.7) |
| `bio/HRTrendChart`, `RHRTrendChart`, `HRVTrendChart` | sparkline-ish line (§12.4) | primary token |
| `bio/WeeklyLoadChart`, `WeeklyZoneSummary` | bar / stacked bar | zone ramp |
| `bio/ReadinessWidget` | radial + score (§8.8) | readiness set |
| `workout/HRTimeline` | gradient-stroke line (§12.8) | zone ramp |
| `workout/ElevationChart` | gradient area (§12.8) | teal `#14b8a6` |
| `workout/GPSMap` | Leaflet polyline (§12.9) | zone ramp |
| `workout/Swiss3DMap` | CesiumJS terrain (§12.9) | — |
| `pages/WorkoutAnalytics` | multiple, inline | mixed |

**Program ▸ Overview's phase changes** (`program/PhaseChanges.tsx`) lay out the
server's `phase_summary` (`src/phase_summary.py`), never a count made in the
browser: each phase's "Your Program" card gains its weekly shape
(`SessionsPerWeekRows`), the server's "What changes" lines, new sessions (`+`,
modality-coloured) and gone ones (struck through), and the loaded lifts' first
→ last weight; below the phases, "How the phases change" reads every session
(or, toggled, every exercise) against every phase as times per week. A summary
is matched to its segment by position, because the calendar numbers weeks from
1 while `week_number` may start later. iOS shows the same items
(design-system §6.26).

**Planned against recorded zones** (`bio/ZonePlanComparison.tsx`, no Recharts):
the planned minutes are a zone-coloured outline, the recorded minutes a fill over
it, "22/8 min" at the end of each row. The Analytics ▸ Progress intensity split draws
it from `intensity.zones` over the block. `PlannedZones` draws a workout's
"Against the plan" from `analysis.planned` (`src/analytics/hr_plan.py`): the zone
minutes that count — only where an exercise prescribes zones, inside the times the
watch logged for it — against the same exercises' planned minutes, a caption for how
they were counted, and a row per exercise (prescription, "12 of 15 min", "not timed",
"not counted"; words in `lib/zonePlan.ts`). iOS draws the same
(design-system §6.35).

**Rule this inventory implies:** a chart's colors come from a *named system* (§8), not from the author's judgement at the call site. `WorkoutAnalytics` defines series colors inline and is the one place that breaks this — noted in the fix plan (FIX-6) as low priority, since the values it picks are correct today.

### 12.1.2 Chart Theme-Awareness

Charts split their colors into two categories, and the split is the thing to get right:

| Category | Source | Why |
|---|---|---|
| **Semantic marks** — bars, lines, cells that *mean* something | hardcoded hex from §8 | The color is the information. Amber must stay amber in Zen. |
| **Chart chrome** — axes, ticks, grid, cursor, tooltip surface | `var(--color-*)` tokens | Chrome must recede against whatever background the theme sets. |

Currently ~30 hardcoded hex values vs ~32 `var(--color-*)` references across the chart files — roughly the right ratio, but not cleanly split. Some axis and reference-line colors are still hardcoded and will read wrong in Military and Zen (FIX-6).

**Tooltip surface — always tokens, no exceptions:**
```tsx
<Tooltip
  cursor={{ fill: 'var(--color-muted-foreground)', fillOpacity: 0.08 }}
  contentStyle={{
    background: 'var(--color-card)',
    border: '1px solid var(--color-border)',
    borderRadius: '0.5rem',
    fontSize: '11px',
  }}
/>
```

Several components go further and render a fully custom tooltip node — `rounded border border-border bg-card px-2 py-1 text-[10px]` — with each series' label tinted to its own series color via inline `style={{ color: p.color }}`. Prefer this when a tooltip shows more than two series; the color tie-back is faster to read than a label list.

### 12.2 Donut Chart (Modality Distribution)

```tsx
<PieChart>
  <Pie
    data={data}
    cx="50%"
    cy="50%"
    innerRadius={54}
    outerRadius={80}
    paddingAngle={2}
    dataKey="value"
    animationBegin={200}
    animationDuration={800}
  >
    {data.map((entry) => (
      <Cell key={entry.modality} fill={MODALITY_COLORS[entry.modality].hex} />
    ))}
  </Pie>
</PieChart>
```

Center label (absolute positioned over the chart):
```tsx
<div className="absolute inset-0 flex flex-col items-center justify-center">
  <span className="text-2xl font-bold">{dominantPct}%</span>
  <span className="text-xs text-muted-foreground">{dominantLabel}</span>
</div>
```

### 12.3 Bar Chart (Volume Over Time)

```tsx
<BarChart data={weeklyVolume} barSize={8} barGap={2}>
  <XAxis
    dataKey="week"
    tick={{ fontSize: 10, fill: 'var(--color-muted-foreground)' }}
    axisLine={false}
    tickLine={false}
  />
  <YAxis
    tick={{ fontSize: 10 }}
    width={28}
    axisLine={false}
    tickLine={false}
  />
  <Tooltip
    cursor={{ fill: 'var(--color-muted-foreground)', fillOpacity: 0.08 }}
    contentStyle={{
      background: 'var(--color-card)',
      border: '1px solid var(--color-border)',
      borderRadius: '0.5rem',
      fontSize: '11px',
    }}
  />
  <Bar dataKey="Strength"     fill="#ef4444" radius={[3, 3, 0, 0]} />
  <Bar dataKey="Conditioning" fill="#0ea5e9" radius={[3, 3, 0, 0]} />
  <Bar dataKey="Durability"   fill="#f59e0b" radius={[3, 3, 0, 0]} />
  <Bar dataKey="Mobility"     fill="#10b981" radius={[3, 3, 0, 0]} />
</BarChart>
```

**Key styling decisions:**
- `axisLine={false} tickLine={false}` — clean axes without ticks
- `radius={[3, 3, 0, 0]}` — rounded tops only (flat bottom touches the axis)
- Tooltip uses CSS tokens for theme-awareness
- Legend uses modality colors

### 12.4 Line Chart (Sparklines)

```tsx
<LineChart data={sparkData}>
  <Line
    type="monotone"
    dataKey="value"
    stroke={color}
    strokeWidth={1.5}
    dot={false}
    connectNulls
  />
</LineChart>
```

Sparklines have no axes, no tooltip, no legend — just the line. `connectNulls` handles gaps in data gracefully.

### 12.5 Phase Timeline (Custom, no Recharts)

Proportional segments using flex layout with percentage widths:

```tsx
<div className="flex h-2 rounded-full overflow-hidden">
  {phases.map(phase => (
    <div
      key={phase.id}
      className="transition-all"
      style={{
        width: `${phase.weeks / totalWeeks * 100}%`,
        backgroundColor: PHASE_COLORS[phase.phase].hex,
      }}
    />
  ))}
</div>
```

Current week marker:
```tsx
<div
  className="absolute top-0 bottom-0 w-0.5 bg-foreground"
  style={{ left: `${currentPct}%` }}
/>
```

### 12.6 Stacked Bar (Composition Over Time)

For "what was this made of" across a time axis — sleep stages per night, zone minutes per week:

```tsx
<Bar dataKey="Deep"  stackId="sleep" fill="#1d4ed8" radius={[0, 0, 0, 0]} />
<Bar dataKey="REM"   stackId="sleep" fill="#7c3aed" radius={[0, 0, 0, 0]} />
<Bar dataKey="Light" stackId="sleep" fill="#38bdf8" radius={[0, 0, 0, 0]} />
<Bar dataKey="Awake" stackId="sleep" fill="#6b7280" radius={[4, 4, 0, 0]} />
```

**Two rules that make stacks read correctly:**

1. **Only the topmost segment gets a radius.** Every lower segment is `[0,0,0,0]`; the last one declared is `[4,4,0,0]`. Rounding an interior segment carves a visible notch into the stack.
2. **Stack order is semantic, not arbitrary.** Deep → REM → Light → Awake runs deepest-at-the-bottom, so the stack reads as a depth profile. Reordering for visual balance destroys the meaning.

The sleep palette is its own ordered ramp (indigo → violet → sky → gray) — depth encoded as saturation, with wakefulness the only desaturated band so gaps in sleep are the thing the eye catches first.

### 12.7 Dual-Axis Composed Chart (PMC)

The Performance Management Chart plots three quantities with different units on one canvas — the densest chart in the app:

```tsx
<Cell fill={entry.tsb >= 0 ? '#10b981' : '#ef4444'} fillOpacity={0.7} />  {/* Form: bars, signed */}
<Line stroke="#f97316" ... />   {/* Fatigue (ATL) */}
<Line stroke="#3b82f6" ... />   {/* Fitness (CTL) */}
```

**Patterns worth reusing:**

- **Signed values get per-`Cell` conditional fill**, not two series. Form above zero is emerald, below is red — one dataset, colored by sign. This is the general answer for any diverging metric.
- **`fillOpacity={0.7}` on the bars** pushes them behind the lines without a z-index fight. Bars are context; lines are the trend.
- **Mixed forms encode mixed roles.** Bars = discrete daily state, lines = smoothed accumulation. Using three lines would make them look like three of the same thing.

**When to allow a second Y axis:** only when both series are genuinely watched together *and* their units cannot be normalized. Two axes double the reader's work — a second chart is usually the better answer.

### 12.8 Gradient Encoding (Continuous Data)

Two workout charts encode a continuous variable into a gradient rather than a discrete color.

**Gradient area — `ElevationChart`.** A single teal hue fading to near-transparent, giving the profile visual mass without competing with the line:

```tsx
<linearGradient id="elevGradient" x1="0" y1="0" x2="0" y2="1">
  <stop offset="0%"   stopColor="#14b8a6" stopOpacity={0.4} />
  <stop offset="100%" stopColor="#14b8a6" stopOpacity={0.05} />
</linearGradient>
```

**Gradient stroke — `HRTimeline`.** The more interesting technique: the *line itself* is painted with a horizontal gradient whose stops are computed per-sample from HR zone, so a single continuous stroke shows zone drift over the session:

```tsx
stops.push({ offset: `${(offset * 100).toFixed(1)}%`, color: ZONE_COLORS[zone] })
```

Paired with faint zone bands behind the line (`rgba(148,163,184,0.06)` and siblings) so absolute zone position stays readable while the stroke shows the transitions.

**Rule:** reach for a gradient when the underlying variable is genuinely continuous. For categorical data a gradient invents an ordering that isn't there.

### 12.9 Maps (Leaflet + CesiumJS)

Two non-Recharts geospatial views:

**`GPSMap`** — `react-leaflet`, route drawn as `Polyline` segments colored by HR zone (§8.7), start/end marked with `#22c55e` / `#ef4444` dot icons. Container: `rounded-lg overflow-hidden border border-border isolate`.

`isolate` is required. Leaflet sets high z-indexes on its panes; without a new stacking context the map paints over sheets and dialogs.

> **Resolved 2026-07-30 (was FIX-3).** The tile layer was pinned to CartoDB's `dark_all` basemap, which dropped a ~360px dark slab into Light and Zen — the most visible theme break in the app. The basemap is now selected from the active theme:
>
> ```tsx
> const DARK_THEMES = new Set(['dark', 'military'])
> const { resolvedTheme } = useTheme()
> const tileUrl = basemapUrl(DARK_THEMES.has(resolvedTheme ?? 'dark'))
> …
> <TileLayer key={tileUrl} url={tileUrl} />   // key forces a clean tile swap
> ```

**Theme lightness grouping.** Military is a dark surface and groups with `dark`; Zen is warm off-white and groups with `light`. Any component branching on lightness rather than theme identity should use this same grouping — if a third such component appears, lift `DARK_THEMES` into a `useIsDarkTheme()` hook.

**`Swiss3DMap`** — CesiumJS over swisstopo terrain, loaded from CDN at runtime (`loadCesium()` injects the script, resolves once `window.Cesium` exists) rather than bundled. Keeps a very large 3D dependency out of the main bundle for a view most sessions never open.

**Rule for heavy visualization deps:** load at runtime behind an interaction, show the standard loading state while it resolves, and fail to a real error state — `Swiss3DMap` rejects with `Failed to load CesiumJS` rather than hanging.

### 12.10 Choosing a Chart Form

| The question | Form | Example |
|---|---|---|
| What is this made of, right now? | donut (§12.2) | modality distribution |
| What was this made of, over time? | stacked bar (§12.6) | sleep stages, weekly zones |
| How much, per period? | bar (§12.3) | weekly volume |
| Which direction is this trending? | line / sparkline (§12.4) | HRV, RHR, e1RM |
| Two accumulations plus a signed balance? | dual-axis composed (§12.7) | PMC |
| How did a continuous value vary along a path? | gradient stroke/area (§12.8) | HR timeline, elevation |
| Where did this happen? | map (§12.9) | GPS route |
| How are fixed spans laid out in sequence? | flex timeline, no library (§12.5) | phase bar |

**Before adding a new chart:** find its row here first. If nothing fits, the new form needs a subsection in this section, not a one-off in a page component.


### 12.11 A Chart Reads Its Numbers

A chart is a picture to a screen reader, and Recharts' marks say nothing useful one by one.
Every chart sits in `components/shared/ChartFrame.tsx` — the only file that imports
`ResponsiveContainer` — which makes it one image named by what it draws and what its
numbers are:

```tsx
<ChartFrame label="Resting heart rate by day" height={160}
  summary={say.series(data.map((d) => d.rhr), 'bpm')}>
  <LineChart data={data}>…</LineChart>
</ChartFrame>
// role="img" aria-label="Resting heart rate by day. Latest 48 bpm, average 50, from 46 to 55"
```

`lib/chartSummary.ts` (`import * as say`) words the numbers as the phone does
(`ChartSummary`, design-system §6.57), so the two clients say a chart the same way:

| Function | For | Says |
|---|---|---|
| `say.series(values, unit, format?)` | a value over time | "Latest 48 bpm, average 50, from 46 to 55" |
| `say.range(values, unit, format?)` | a recording, where no point is "the latest" | "Average 142 bpm, from 98 to 171" |
| `say.shares([{ name, value }])` | parts of a whole | "Zone 2 62 percent, Zone 3 20 percent" — largest first, zeros left out |
| `say.named(name, summary)` / `say.join(...)` | several series in one chart | "Fitness: latest 45, … . Fatigue: latest 52, …" |

Each returns `null` with nothing to say, and the frame then reads its label alone. The
`label` is required (the design test fails on a frame without one) and says what is drawn,
not the card's title again when the title is vaguer. `say.oneDecimal` is the format for
loads and hours; the default rounds.

---

## 13. Page & Layout Patterns

### 13.1 App Shell

```tsx
<div className="flex h-screen overflow-hidden bg-background">

  {/* Desktop: always there */}
  <div className="hidden w-56 flex-col md:flex">
    <Sidebar />
  </div>

  {/* Under md: the same sidebar as a drawer */}
  <Sheet open={mobileNavOpen} onOpenChange={setMobileNavOpen}>
    <SheetContent side="left" className="w-56 p-0 md:hidden">
      <Sidebar onNavigate={() => setMobileNavOpen(false)} />
    </SheetContent>
  </Sheet>

  {/* Main area */}
  <div className="flex flex-1 flex-col overflow-hidden">
    <TopBar />   {/* the menu button, under md */}
    <main className="flex-1 overflow-hidden flex flex-col">
      <AnimatePresence mode="wait">
        <div key={pathname} className="contents">{outlet}</div>   {/* §9.1 */}
      </AnimatePresence>
    </main>
  </div>

</div>
```

**The drawer** (`uiStore.mobileNavOpen`) starts closed and is never persisted. It slides in
from the menu button (44 px), holds focus, and closes on Escape, the scrim and a followed
link — all of it `ui/sheet`'s. Until 2026-11-11 one persisted `sidebarOpen`, true by
default, drove both the desktop column and an unanimated overlay, so a phone opened every
page behind the navigation. Nothing on desktop ever toggled the column; it is now simply
there. Links in the drawer are 44 px tall on a coarse pointer.

### 13.2 Sidebar Navigation

The sidebar is grouped by the journey in `docs/information-architecture.md`,
not by feature age. Each group has an eyebrow label in the §13.6 style; the
items under it are plain `NavLink`s. The "You" group is Profile (the athlete)
and Settings (the configuration: connections, account, appearance) — the
phone keeps the same split with Settings pushed from Profile's gear.

```tsx
<nav className="p-2 space-y-3" aria-label="Primary">
  {NAV_GROUPS.map(group => (
    <div key={group.label} className="space-y-0.5">
      <p className="px-3 pt-2 pb-1 text-[10px] font-medium uppercase tracking-widest text-muted-foreground/50 select-none">
        {group.label}
      </p>
      {group.items.map(item => (
        <NavLink
          to={item.to}
          end={item.end}
          className={({ isActive }) => cn(
            'flex items-center gap-3 rounded-md px-3 py-2 text-sm font-medium transition-colors',
            isActive
              ? 'bg-primary/10 text-primary'
              : 'text-muted-foreground hover:bg-accent hover:text-foreground'
          )}
        >
          <item.icon className="size-4 shrink-0" />
          {item.label}
        </NavLink>
      ))}
    </div>
  ))}
</nav>
```

| Group | Items | Why it is a group |
|---|---|---|
| Train | Today `/` · Program `/program` · Analytics `/analytics` · Log `/log` | Where the athlete lives day to day: today, the plan, how it is going, the record — the phone's tab order (Analytics before Log since 2026-10-16, which folded the Insight group in) |
| Library | Explore `/explore` | Reference and inspiration; its CTAs start the builder |
| You | Profile `/profile` | Configuration — visited to change something |
| Dev | Dev Lab `/dev` | Developer tooling; dev builds, and in production users whose Supabase `app_metadata.roles` has `dev` (`src/lib/featureFlags.ts`) |

The builder is **not** a nav item. It is a flow at `/program/new`, launched from
the Home and Program empty states, "Start a new program" at the bottom of
Program ▸ Overview, and Explore's "Build with this". Old paths (`/builder`, `/import`,
`/bio`, `/exercises`, `/philosophies`, `/program/history`) redirect through
`components/layout/LegacyRedirect.tsx`, which preserves the query and router
state; anything else lands on `pages/NotFound.tsx`.

Active state: primary-tinted background + primary text. Inactive: muted text that brightens on hover.

### 13.3 Dashboard with Side Panel

```tsx
<div className="flex h-full overflow-hidden">

  {/* Main scrollable content */}
  <div className="flex-1 min-w-0 overflow-y-auto p-6 space-y-6">
    ...content...
  </div>

  {/* Right panel — slides in */}
  <AnimatePresence mode="wait">
    {selectedDay && (
      <motion.div
        initial={{ width: 0 }}
        animate={{ width: 420, transition: { duration: 0.25, ease: 'easeInOut' } }}
        exit={{ width: 0, transition: { duration: 0.25, ease: 'easeInOut' } }}
        className="shrink-0 overflow-hidden border-l"
      >
        <div className="w-[420px] h-full overflow-y-auto">
          <DayWorkoutPanel day={selectedDay} onClose={() => setSelectedDay(null)} />
        </div>
      </motion.div>
    )}
  </AnimatePresence>

</div>
```

### 13.4 7-Column Week Grid

```tsx
<div className="overflow-x-auto">
  <div className="grid grid-cols-7 gap-1.5 min-w-[700px]">
    {DAYS.map(day => (
      <DayColumn key={day} day={day} ... />
    ))}
  </div>
</div>
```

`min-w-[700px]` + `overflow-x-auto` on the container allows horizontal scroll on mobile without breaking the 7-column layout.

### 13.5 Step Wizard Layout

```tsx
<div className="flex h-full flex-col overflow-hidden">

  {/* Progress indicator */}
  <StepIndicator currentStep={step} totalSteps={4} />

  {/* Step content — animated */}
  <div className="flex-1 overflow-hidden relative">
    <AnimatePresence mode="wait" custom={direction}>
      <motion.div
        key={step}
        custom={direction}
        variants={getStepVariants(direction)}
        initial="enter"
        animate="center"
        exit="exit"
        className="absolute inset-0 overflow-y-auto p-6"
      >
        {renderStep(step)}
      </motion.div>
    </AnimatePresence>
  </div>

  {/* Nav buttons */}
  <div className="border-t p-4 flex items-center justify-between shrink-0">
    <Button variant="ghost" onClick={goBack}>Back</Button>
    <Button onClick={goForward}>
      {isLastStep ? 'Generate' : 'Next'}
    </Button>
  </div>

</div>
```

`absolute inset-0` on the step content div allows `AnimatePresence mode="wait"` to stack-and-replace without layout shifts.

### 13.6 Explorer Landing Page Pattern

**Use case:** Browsing/selecting from a collection (philosophies, modalities, exercises, equipment profiles, injury flags, standards).

**Structure:**
```tsx
<div className="h-full overflow-y-auto">
  <div className="max-w-2xl mx-auto px-8 py-12 space-y-10">
    
    {/* Header section */}
    <div className="space-y-3">
      <p className="text-[10px] uppercase tracking-widest text-muted-foreground/50 font-medium">
        Category label
      </p>
      <h2 className="text-2xl font-semibold leading-snug">
        {count} items.
      </h2>
      <p className="text-sm text-muted-foreground leading-relaxed max-w-lg">
        Brief description of what this collection represents and how it's used in the system.
      </p>
    </div>

    {/* Card grid */}
    <div className="space-y-3">
      <div className="grid grid-cols-2 gap-2">
        {items.map(item => (
          <button
            key={item.id}
            onClick={() => onSelect(item)}
            className="flex items-start gap-2.5 rounded-lg border border-border/30 bg-card/40 px-3 py-2.5 text-left
                       transition-all hover:border-primary/40 hover:shadow-md hover:-translate-y-px hover:bg-muted/20 group cursor-pointer"
            style={{ borderLeftColor: item.color, borderLeftWidth: 2 }}
          >
            <div className="min-w-0 flex-1">
              <p className="text-xs font-medium leading-snug truncate group-hover:text-primary transition-colors">
                {item.name}
              </p>
              <p className="text-[10px] text-muted-foreground/60 mt-0.5">
                {item.metadata}
              </p>
            </div>
          </button>
        ))}
      </div>
    </div>

    {/* Footer hint */}
    <p className="text-[10px] text-muted-foreground/30 text-center pb-4">
      Select an item to see details
    </p>
    
  </div>
</div>
```

**Key patterns:**
- **Centered column:** `max-w-2xl mx-auto` keeps content readable, not stretched
- **Generous top padding:** `py-12` gives breathing room
- **Hierarchical spacing:** Small gaps within sections (`space-y-3`), larger between sections (`space-y-10`)
- **Color-coded borders:** `borderLeftColor: item.color, borderLeftWidth: 2` — semantic color shows category/type at a glance (the philosophies' landing leads each card with a `ModalityMark` tile instead, §13.7)
- **Hover feedback:** `hover:-translate-y-px hover:shadow-md` — lift on hover confirms interactivity
- **Metadata line:** `text-[10px] text-muted-foreground/60` — shows count or secondary info without competing with title

**When to use:**
- Browsing mode before selection (Explore tab for philosophies/modalities/exercises)
- Profile tab sub-sections (equipment picker, injury flags, standards)
- Any "choose from collection" UI

**When NOT to use:**
- Active training view (calendar, session detail) — use dense layouts
- Forms with many fields — use vertical stack with labels
- Dashboards with live data — use cards with metrics, not landing page pattern

---

### 13.7 Explorer Detail: a Philosophy at a Glance

**Use case:** Explore ▸ Philosophies' detail
(`components/explore/philosophy/PhilosophyPage.tsx`). It lays out the server's `glance`
(`GET /api/philosophies/glance`, and `glance` on
`GET /api/philosophies/<id>/describe`, `src/explore_philosophy.py`): the same
keys for every philosophy, numbers and ids rather than prose, so two can be set
side by side. Nothing is computed in the browser.

**A hero, then one thing at a time** (since 2026-11-23). The page was one scroll —
header tiles, mix bars, the track carousel, session tiles, goals, requirements, the
method, lineage — and everything competed. It is now a hero and four sections behind a
`SubTabs` row, and the URL says which: `?topic=philosophies&id=<id>&view=overview|program|
sessions|method&session=<archetype id>` (`philosophy/views.ts` `parseView`; `pages/Explore.tsx`
writes it with replace, so Back still leaves the page; a `session` alone means Sessions).
Words stay on demand and open in place (`InlinePanel`, `Collapse`), never in a drawer.

- **Hero** (`PhilosophyHero.tsx`) — a `ModalityMark` tile, the name (an `h2`), two lines
  of the summary (*More…* opens the rest: models, borrows), and one line of facts
  with no boxes: weeks · days a week · minutes · tracks and phases · `LevelScale`. Two
  actions: *Build a program* and *Compare with…*.
- **Overview** (`OverviewTab.tsx`) — four plain cards (`rounded-xl border bg-card p-5`, a
  quiet uppercase label): *The week* (the main track's modalities as rows — mark, name,
  × a week — and the easy → hard bar with its legend), *What it builds* (goals, *progress
  is …*, the standards with a flask on the tested ones, *How progress is measured* opening
  the measures card under the row), *What you need* (equipment, what each track expects
  you to own, borrows), *Most alike*; then the lineage (§13.8).
- **Program** (`PhilosophyTracks`) — one card a track, flipped through (a scroll-snap
  strip: the track's name chip, the arrows or a swipe; it opens on the main track). With
  several tracks a good slice of the next card shows at the edge (6rem less than the
  strip; 3rem on a phone), dimmed, and a click anywhere on it brings it in. A
  card is the whole track: name, who it is for, `LevelScale`, weeks, days, minutes, tests,
  the mix as icons, the `PhaseTimeline` (labelled *Timeline*, with the track's weeks: a
  block a phase, as wide as its share of the weeks, in its kind's colour, its name on it
  and "wk 5–8" under it; a block opens its phase), its description, then its
  phases as cards — the kind's colour, weeks, `WeekDays` (seven cells, M T W T F S S, filled for training and dashed for rest,
  with "4 training · 3 rest" under them — the source's own week where it writes one,
  else the app's example of it, `daysExample`, said as "· example week"; unlettered
  only when the server could build no example), the
  mix as icons, the intensity bar. A phase card opens the phase under them: the full week (`PhaseWeek`,
  each day's piece and each module led by its mark), description, what it builds, how
  hard, tests. A contract module whose session the package writes links to it — *See the
  session* opens it in the browser (`sessionLink.ts`).
- **Sessions** — the session browser (§13.13) over the document's `groups` and `sessions`.
- **Method** — tiles: rules from the source, sources, app decisions, not modelled yet;
  each opens its list under the tiles, the rules open on arrival.

An athlete's own method (`own` on the philosophy, the glance and the describe
document) wears no badge (since 2026-11-24: every method will be an athlete's own); on
the landing the athlete's methods lead under *Your methods* and the heading counts the
shipped philosophies alone.

**Shortened text opens with *More…* and closes with *Less*** — `components/shared/MoreToggle.tsx`,
the one link under any clamped paragraph or folded note (the hero's summary, a track's
description). No other wording ("About this track", "Read more"); a list that shows some
of its rows keeps *Show all N* / *Show fewer*.

**Editing your own method.** For an own method the hero adds one "…" menu — *Edit
description*, *Rename*, *Revise* (`canEdit`: the builder is on for the account) — and, while
editing, a *Done editing* button in its place. *Rename* is
`components/methods/RenameMethodDialog.tsx`, the same dialog the builder's method card
opens. *Edit* is a switch: while it is on, each piece of the method's text —
its summary (in the hero), a track's name and description, and in the session browser's
open session its name, notes and a movement's note — is an `EditableText` (`components/methods/MethodEdit.tsx`) with a pencil that
opens a field in place; Save writes that one field at once through
`PATCH /api/methods/<id>` (no build) and the page reads itself again. Numbers and
structure are never fields: the line under the header says they change with Revise.
A refusal is the server's sentence, beside the field. The one exception is a session: one
the athlete composed by hand (My sessions) or one of their methods is edited whole —
exercises, blocks, numbers — in the session edit dialog (§13.15).

The archetype detail leads with the session's blocks (§13.12); phases, levels,
equipment, scaling and sources follow, then the lineage.

The landing keeps §13.6's outline; its card is neutral (`rounded-xl border bg-card`) and
leads with the philosophy's `ModalityMark` tile, then the name, one mono line (sessions a
week · minutes · weeks · tracks or phases), the mix as icons (`MixLegend`) and the
`LevelScale`, read from the same `glance`.

**Key patterns:**
- **One glance vocabulary** (`Glance.tsx`): `LevelScale` (four ranks, one chevron for novice to
  four for elite, every one always drawn so it is the same size whatever is served — in
  full where served, faint where not; each names its level on hover; one form everywhere), `StatTile` (with `active`),
  `InlinePanel`,
  `ModalityGlyph` (`lib/modalityIcons.ts`, the lucide counterparts of the
  phone's `ModalityStyle.icon`), `MixLegend`, `WeekDays`, `PhaseTimeline`, `PhaseBar` (the comparison's
  unlabelled bar on a shared scale), `IntensityBar`. A comparison view reuses them as they are.
- **A modality is its mark** — `ModalityMark` (§8.1) beside the name; no border, stripe,
  fill or tag in its colour. Phase kind (§8.2) and heart-rate zone (§8.7) keep their
  bars; surfaces neutral; levels uncoloured. `designRules` holds it.
- **A card is a `<button>` with `items-stretch`**: Chrome's button sets
  `align-items: flex-start`, which shrank the bars and let titles overflow.

### 13.8 Explorer Detail: Lineage

**Use case:** every Explore detail says what leads into it and what follows
from it, one level each way: Philosophy → Framework → Modality → Archetype →
Exercise → Movement (`components/explore/LineageSection.tsx`, fed by
`lib/exploreLinks.lineageOf` over `GET /api/explore/links`). A pill is neutral — its
level's icon and its name; the coloured left border it had is gone (2026-11-23).

```tsx
<LineageSection
  lineage={lineage}                       // null while the links load: a pulse
  emptyUp="No framework schedules this modality."
  emptyDown="No archetype is written for this modality."
/>
```

**Key patterns:**
- **Two `Section`s side by side** ("Leads into it" / "Follows from it"), stacking
  under `md`, in one `rounded-lg border border-border/40 bg-card/30 p-3` box,
  placed just above Similar.
- **Groups, then pills.** A group is a label and a count (`Archetypes · Wildman 3`,
  a track's name, a slot role); many-to-many levels group by philosophy. A pill
  (`LineagePill`) carries its topic's icon, a mono note (`2/wk · committed`,
  a phase, a slot role) and its level's colour as a 2px left border (§8.11, the
  landings' colour-coded border); past 12 a group collapses to "Show all N".
- **A pill opens the detail it names** by pushing `?topic=&id=` — Back steps back
  along the trail. What has no detail (a prerequisite concept, a slot-filter
  alias) is a dashed, unclickable pill.
- **Say why a side is empty** — every caller passes both sentences; a philosophy
  has nothing above it, a movement's lower side is only its filter groups.
- **The links come from the server**, computed with the selector's own slot rule
  (`src/explore_links.py`): slots name their exercises by `exercise_ids`, which
  a client-side pattern match misses. The exercise's progression chain
  (`PrereqChain`) reads the same document: `requires` and `unlocks` from both ends.

### 13.9 Explorer: Equipment Facets

**Use case:** Explore ▸ Equipment — pick equipment, read what it enables, narrow
by picking results (`components/explore/EquipmentPanel.tsx`, logic in
`lib/equipmentExplorer.ts`, data from `GET /api/explore/links`' `equipment`).

**Key patterns:**
- **The generator's rule, not a looser one.** An exercise or a session (archetype)
  is enabled when the selection covers *every* item it needs; open space is free.
  A modality needs one enabled archetype; a framework is whole when each modality
  it schedules has one of its own package's, *partly* (dimmed, "2 of 3
  modalities") when only some do. The server says what each needs; the client
  only tests coverage, and `test_explore_links.py` pins that to the selector.
- **Equipment chips** are selection toggles, not the colour-tinted filter chip:
  filled in the primary colour when chosen, transparent with muted text and a
  plain border when not (`toggleStyle`; *Show* uses it too), so what is selected
  reads at a glance. Result chips keep §13.6's tint, whose colour names a level.
  Grouped by `lib/equipment.ts`' `EQUIPMENT_GROUPS` (shared
  with the builder's `EquipmentPicker`). An unchosen chip shows **+N** — how many
  more results adding it opens, broken down in its title; one nothing needs is
  dashed and disabled. Presets (equipment profiles) and *Clear* sit above.
- **Facets.** *Show* toggles which of Modalities · Frameworks · Movements ·
  Exercises are on screen. A result chip in its level's colour (§8.11) picks or
  unpicks; ↗ opens its detail. Picks are OR within a list and AND across lists,
  and a list ignores its own picks, so a second can still be added. A pick the
  others rule out stays, dimmed "no match"; one the equipment no longer enables,
  "not enabled" — both so they can be unpicked.
- **The URL is the state** (`?topic=equipment&eq=…&show=…&m=…&f=…&v=…&x=…`),
  `&bw=0` when bodyweight is off; replaced on every change; ↗ pushes, so Back returns to the same view.
- **Bodyweight / open space** is a toggle of its own, on by default: what needs
  nothing counts, as the generator assumes. Off (`bw=0`), the lists keep only an
  exercise that needs some of the chosen equipment and a session that needs some
  or takes such an exercise; a framework's "N of M modalities" still counts every
  session. A preset turns it back on.
- With nothing selected the lists show what bodyweight and open space alone
  enable, or nothing with bodyweight off.

### 13.10 Session Briefing

Before a session: one row an exercise, one mark for every time it was done.
`components/session/SessionBriefing.tsx` lays out the server's document
(`GET /sessions/briefing`, `api/briefing.ts`; the package's `briefing.yaml` decides what
an item is) between a session's header and its exercises, while the session is still to
do. It formats nothing: every sentence arrives as text. The phone's is design-system §6.61,
and `lib/briefing.ts` reads the document as its `SessionBriefing.rows` does.

- **One card, a row an exercise** (`briefingRows`): the name with today's numbers trailing,
  the strip with its caption and a chevron, the item's one suggestion under its last row
  (`--warn` only for `confirm_pending`, said by the first item only). An item of one
  exercise is named by the item, its caption the short cycle position ("Step 19 of 32"),
  else the server's count ("27 sessions", "First time"); an item of several exercises is
  headed once.
- **The strip**: every earlier time (`exercises[].run`) as one mark, oldest first, then
  today's as the plan in the modality colour. Height is the time's number (`markHeight`:
  the run's lowest a third, its highest the whole); `--done` clean or made, muted logged,
  and missed (`--bad`) and not confirmed (`--warn`) **outlined**. The newest
  `STRIP_MAX` of a longer run; the caption counts them all. Hidden from a screen reader:
  the row is one `<button>` whose label says name, today, caption, the last time with its
  status in words and the suggestion (`rowLabel`).
- **Its sheet** (`BriefingHistorySheet`, on `ui/sheet`): today's numbers large, the cycle
  text over a thin bar in the modality colour, the suggestion with its icon, the standard,
  the run as bars — one image named by its metric and `chartSummary.series`; fewer than
  three points or a run that never changes is no chart (`rowSeries`); a long run scrolls
  from its newest — then **every** earlier time newest first, its status an icon and a
  word, and the package's note. A session the briefing asks to confirm first has a Confirm
  link on its line; the banner that used to lead the block is gone.
- **States**: nothing while it loads (the session is already on screen), `ErrorBanner`
  with Try again when it fails, and nothing at all when the briefing adds nothing to the
  prescription (`saysSomething`). Mock mode answers an empty briefing.

`SessionBriefing.test.tsx`.

**An answered session is never one to confirm.** `pending` lists only sessions still to answer;
one logged clean above the module's RPE gets no Confirm and the suggestion says why it did not
count. `ModuleProgress` words its verdict through `lib/moduleVerdict.ts` (the phone's
`ModuleVerdict.swift`; change both), the ceiling from `session.modules[].max_rpe`.


### 13.11 Explorer: Comparing Philosophies

**Use case:** Explore ▸ Philosophies ▸ Compare
(`components/explore/compare/ComparePage.tsx`), `?topic=philosophies&compare=a,b[,c]`.
Reached from the landing's **Compare** toggle (the cards tick, numbered, up to three;
a bar at the bottom says Compare 2 / 3), a philosophy's **Compare with…** (most alike
first, by the landing's likeness) and the compare button on its Similar rows. Pushed, so
Back returns; adding or removing a column replaces.

- **Columns of the same rows**: a label column, then one column per philosophy
  (`gridStyle`); each row is a glance piece of §13.7 as it is — `StatTile` numbers,
  `LevelScale`, `ModalityMix` + `MixLegend`, `IntensityBar`, `PhaseBar` on one scale for
  every track (`scale.trackWeeks`). Nothing is compared in the browser: the server says
  what every column shares (a "Both" / "All three" line above the row), what one has alone
  and what two of three hold, and which rows read alike (`same`).
- **Only differences** hides the rows that read alike; a row that reads alike says
  "same for all" under its label.
- **Column head**: the name (opens the philosophy), a track menu when it has several (it
  drives the tracks' emphasis, *You already own*, For you and Build), × while there are
  three, **Build with this** (prefills the builder with that track); **+ Add** in the label
  column while there are two.
- **For you** runs on request (each column is a whole program): one column after another,
  "Waiting…" → "Generating…" → the rows — runs or not (the server's reasons), a week's
  days · sessions · minutes, mix, intensity, phases, your kit (what it lacks, sessions it
  passes over for it), held back, tests. What the profile did not say is named once above
  the rows, with a link to Profile.
- **Phone width**: the grid scrolls sideways under a sticky label column; section titles
  and the full-width lines stay in view (`WideLine`).
- **How alike** ends the page: each pair's likeness bar with its two reasons.

### 13.12 Workout Blocks

A session is drawn as **blocks**, never as a flat list of slots: what opens it, what
repeats in rounds or every minute, the rests, what closes it. The server groups and words
them (`src/session_blocks.py` → `blocks` on an archetype, on a described session and on a
program's session); `components/blocks/WorkoutBlocks.tsx` only lays them out, in Explore's
sessions, the archetype detail and the session panel.

- **Stages.** Consecutive blocks of one stage (Start · Main work · Finisher · Cool-down)
  sit under a small label — only when the session has more than one stage.
- **A block** leads with a mark for its shape (straight sets a dumbbell; a rep scheme draws
  its own steps: a ladder climbs, a pyramid comes back down) and its headline in mono ("6 rounds", "Every minute ×
  20", "21-15-9 for time"), then chips: what is lifted, the intensity, a cap, a rest
  between sets.
- **A round is a rail.** Movements done one after another and then again sit on a rail in
  the session's modality colour, each with its own count a round — the count column is as wide
  as the round's longest count (`lib/blocks.countColumn`), so "10-15-20-15-10" stays on one
  line; the rail's foot says the
  rest between rounds and the way back to the top ("2 min 30 s rest between rounds · 6
  rounds in all"). A lone movement has no rail. Blocks tied by `group` share a bracket
  ("Superset", "Alternate sets").
- **A rest after a block** (`restAfter`, "Then 3 min rest") is a quiet line between it and
  the next block, under a group's bracket when the block closes one.
- **Max reps.** A max-reps block reads "Max reps in 1 min", with no loop back to the top:
  it is scored in reps, not rounds.
- **Rounds of blocks** (`container`, the same on each block inside) sit in one quiet box
  headed by the server's words ("3 rounds · 1 min rest between", "For time · 1 h cap"), a
  superset's bracket inside it, its rest after under it.
- **Words on demand.** Notes, a long load text and what else may fill a slot open under
  the block or the movement; nothing of them shows collapsed.
- **`BlockStrip`** is the session's shape in one line — a segment a block, the main work in
  the modality colour — for a collapsed card.
- **A caller's rows.** The session panel passes `renderMovement`, so each movement is its
  `ExerciseRow` with its logger and swap; a lone movement then gets no block header (the
  row says its numbers), a round keeps its header and rail. When the blocks do not account
  for every exercise (`lib/blocks.blockRows`), the list is drawn flat.

**Rounds are raced only when written so.** "For time" is fixed work as fast as possible; an
EMOM is fixed time. Rounds with a written rest — the session builder's Rounds always writes
one, zero included — read "20 rounds", never "20 rounds for time", in an archetype and in a
program's session alike (the load carries `round_rest_sec`). A block whose role only counts
(the builder's `b1`, `b2`…) has no title.

Colour is the modality's, on the rail and the main work's mark only. A component never
words a prescription: a new wording is a change to `session_blocks.py` and its test.


### 13.14 Shared links

`/s/:token` (`pages/SharedLink.tsx`) is the web's one page outside sign-in besides `/login`: a
sibling of the protected layout in `App.tsx`, in `components/share/ShareLayout.tsx` — no
sidebar, a header that says what was shared (the page's `h1`) and **Open in the app**
(`lib/share.appLink`: the app's own scheme until the web has a permanent domain). It reads
`GET /api/shares/<token>` and nothing else: what the page shows rides in the link's document,
because the reader may be signed out and cannot load the sharer's method.

- **A session** (`components/share/SharedSession.tsx`) is drawn with `SessionExercises`, so a
  round's movements sit in their round as everywhere else (§13.12); each row is the movement
  and its prescription as planned, and opens **in place** (§13.7) to
  `components/explore/ExerciseFacts.tsx` — the exercise's own document, the same component
  Explore's exercise panel draws. One row open at a time; the open row takes the modality's
  colour on its left edge.
- **A method** (`SharedMethod.tsx`) leads with what the reader can do — `MethodsNeeded`: each
  method the link needs with what they have of it (In the app · You have it · You have another
  version · Not saved yet) and one button, **Save to your methods**; signed out, **Sign in to
  save**, which returns to the link. Below it the method as Explore lays one out — the same
  `PhilosophyHero`, `OverviewTab` (`standalone`: no "Most alike", no lineage), `PhilosophyTracks`,
  `SessionBrowser` and `PhilosophyRules`, fed the document the link carries. This page is as wide
  as Explore's (`ShareLayout wide`); a session and a program read as a column.
- **A copy the reader changed is never overwritten unasked**: a 409 `different` turns the button
  into **Replace my version** with a sentence saying what is lost. Every other refusal is one
  sentence (`lib/shareRefusal.saveRefusal`).
- **A program** (`SharedProgram.tsx`) shows its shape — weeks, days, tracks, its phases as one
  bar in the phase kinds' colours — then the methods it needs, then **Build it for me** once
  nothing is missing: `lib/shareRecipe.draftFromRecipe` → `builderStore.loadFromRecipe` → the
  program builder at step 2, as Explore's "Build a program" enters it. The reader's own level,
  equipment and schedule are the builder's later steps; the preview shows it before Start.
- **A revoked or unknown link** says so in words ("This link is no longer shared"), with no
  retry; a failed request is `FailedState` with one.
- **Sharing out** is `components/share/ShareButton.tsx`: it makes the link
  (`POST /api/shares`), then the system's share sheet, else the clipboard (`lib/share.ts`).
  The result is said on the button — "Link copied" for 2.5 s, and to the live region — never
  a toast (toasts are for undo and failed saves). Where neither works the link is shown to
  copy by hand. Among a card's icon actions it is `icon` (the mark alone; a failure is a toast,
  the icon has no room for a sentence). It sits on the session panel, each of Your methods'
  cards, a philosophy's hero in Explore and the Program page's header.
- **Settings ▸ Account ▸ Sharing** (`SharedLinksCard.tsx`) lists the account's live links with
  Remove, and says the one thing that surprises: a link keeps showing what it showed when it
  was shared.

### 13.13 Session Browser

**Use case:** every session a method writes, browsed in one place
(`components/sessions/SessionBrowser.tsx`, model `lib/sessionBrowser.ts`). It lives on
each philosophy's Sessions tab (§13.7) and knows nothing of Explore, so it can be mounted
wherever a set of described sessions is at hand (`DescribedSessionGroup[]` +
`Record<id, DescribedSession>`, the describe document's shapes).

- **List and detail.** From `lg` up, one card split in two that scroll on their own: the
  list (19 rem) and the session picked. Nothing picked shows the first of the list.
- **Toolbar.** `SearchField` (`components/shared/SearchField.tsx`, the Exercises list's
  too) over names, groups, movements and their exercises — every word must be found, the
  list a beat behind the typing (`useDeferredValue`); level pills, only for levels that
  tell sessions apart; group pills, only for groups that hold several; the count
  (`12 of 196`). Nothing found is an `EmptyState` with *Clear*.
- **The list** keeps the server's order — a template's categories as the source runs
  them, a contract's modules, the rest by modality, tests last — under sticky group
  headings with a count (*opens a day* on the warm-up group). A group of one takes no
  heading: its name sits under the session's where they differ. A row is a `<button>`:
  `ModalityMark` (the session's `icon`, a flask for a test), name, minutes; the open one
  is `aria-current` on `bg-muted`. ↑ and ↓ move through the list.
- **The session** (`SessionDetail`) reads like Today's card: the mark on a tile, the
  name, one muted line (modality · minutes · levels), what it needs, the group's advice,
  its `BlockStrip`, then its blocks (§13.12) exactly as everywhere else, its note, and
  the caller's footer (*Open as an archetype*).
- **Narrow.** Below `lg` (`lib/useMediaQuery.ts`) the list stands alone and a session
  opens in a right `Sheet`; closing it lets the selection go.
- **The caller owns** the selection (`selectedId` / `onSelect` — the philosophy page
  keeps it in `?session=`), where a movement leads (`onExercise`), the footer, and the
  fields of a method being edited (`editing`: `name`, `note`, `slotNote` render-props),
  what ends the toolbar (`actions`: *New session* in My sessions) and whether something
  is open over it (`covered`: a narrow screen's sheet stays shut under the edit dialog).

### 13.15 Session Edit Dialog

**Use case:** a session of the athlete's own, edited where it is read — Explore's Sessions
tab and archetype detail (*Edit session*): one they composed by hand, or one of a method of
theirs (`useSessionEditing`); or one composed from nothing (*New session* in My sessions'
toolbar only, *Compose a session* on the philosophies landing). A shipped method's sessions
are not edited. `components/sessions/EditSessionDialog.tsx`, opened by
`?editSession=<id>|new` (`&editIn=<method id>` for a method's; `sessionEdit.ts`: opening
pushes, so Back closes it) through `SessionEditHost`, which Explore mounts.

- **A mode, so a dialog.** `max-w-5xl`, 90 vh, the whole screen on a phone: a header
  (*Editing Squat day*), the editor scrolling, a footer with Cancel and Save (⌘ ↵). It is
  the only dialog this large — a §7.7 dialog is a question; this is a place.
- **The editor is the session builder's** (`components/sessions/editor/SessionEditor.tsx`,
  shared with Dev Lab ▸ Session builder): the same blocks, numbers, library, drag and focus
  rules, with `layout="dialog"` (the preview beside it from `lg`, under it while the
  library is open) and the server's preview and weeks (`SessionPreview`).
- **Finding an exercise.** One search above the blocks (*Add an exercise: name, movement
  or equipment…*, `searchBar`) adds what it finds as a new block of Main work and puts the
  focus on its first number; *My equipment* narrows it to what the profile has. Each
  movement's ⇄ *Replace* turns its name into a search that lists what is alike before
  anything is typed (`similarExercises`: shared movement patterns, then the category, then
  equipment the athlete has) and keeps the movement's numbers. *Browse exercises* is the
  library column. The focus opens on the search.
- **Each kind asks only what it needs.** EMOM and intervals are one kind, *EMOM /
  intervals*: work, rest and rounds, a count optional on each movement (left out, as many
  as the work allows); a minute's work with no rest is sent as an EMOM. An AMRAP's counts
  make its round; *Max reps* is a kind of its own — one exercise, its minutes, no count (a
  Fight Gone Bad station). Alternating sets name their rest *between
  sets*, a superset *after each round*; Distance and Hold take a weight. Any block's menu
  has *Rest after this block*, which shows the field with the focus in it.
- **Rounds of blocks.** A block's menu has *Repeat in rounds*: the block becomes the first
  inside a *Rounds of blocks* card (rounds, rest between rounds, *For time* with its cap),
  the focus on its rounds. Inside, blocks sit on a rail, numbered 2.1, 2.2…, with no part of
  their own and never rounds themselves; *Add block inside* and an exercise typed into the
  card add one (the focus on its exercise field), and blocks and exercises are dragged in
  between them. A block inside has *Move out of the rounds* (it lands after them); the card
  has *Take the blocks out of the rounds* and *Delete*. A problem inside is drawn at its
  block (`inner`). One level deep only.
- **Escape is the field's first**: a list of suggestions closes, a search empties, a
  Replace gives up, the library closes — then the dialog.
- **Nothing is lost by accident.** The draft is the dialog's, mirrored to
  `sessionStorage` against the session it was opened on, so a reload keeps it; closing a
  changed draft asks (*Leave without saving?* / *Discard changes*). Save is a PUT (a POST
  for a new session); a refusal is drawn at the block and movement it names. A new
  session's first save leads to it in My sessions.
- **A method's session says first what more a save changes.** The server reads it into the
  editor and back (`GET /api/methods/<id>/sessions/<archetype id>`); what would change
  beyond the edit — an exercise choice it keeps one of, a movement picked by its pattern —
  is a list before the editor (*Before you edit Helen*: *Edit anyway* · Cancel), and a
  method the editor cannot write (numbers worked out week by week) is one sentence and
  Close. Most sessions change nothing and open straight on the editor. The footer says
  *Saved into your method, as its next version*; a save under a revision the method has
  moved past is refused (*This method changed since you opened the session*).
- **Then the program, if it has the session ahead.** A save answers `program` — on how many
  days from today the program has the session and how many are left alone (done or
  begun, a temporary change's, a stand-in, a day of a program laid out by hand). The dialog then asks one thing (*Your program has Squat
  day on 2 days from Wed 9 Dec. Use this version there?*): *Use it there* rewrites those
  days (`POST /api/manual/sessions/<id>/apply`, or the method's `…/apply`, which composes a
  warm-up-and-workout day again from its parts; the loaded revision, the program read
  again), *Keep as planned* — or closing — leaves the program alone.

### 13.16 The question round before a method is built

Between the describe form and the build (`components/methods/MethodQuestions.tsx`, roadmap
21.13). The describe form's button first asks the server what the description leaves open
(`POST /methods/questions`); with nothing to ask, or no answer, the build starts as before — a
round never stops a build. Every word of a question is the server's; the screen's own words are
`ROUND_WORDS` in `lib/methodBuild.ts` (the phone's are `MethodBuildWords`: change both).

- **Order:** the title and one line on why; *Already clear from what you wrote* (what the server
  read as known, header and the athlete's own words) when there is any; then a card a question.
- **A card:** the item's header as the section label, the question as the group's legend, its
  options through `components/shared/OptionList.tsx` — native radios, checkboxes where several
  may be chosen, each with a line on what follows — and under them a two-row text field, "Or in
  your own words (optional)", which becomes "Type it here" when a chosen option needs a line.
  A radio pressed again is unpicked: every question may be left alone.
- **What is assumed** is said under a card for as long as it has no answer ("If you leave this:
  …"), and goes when it has one.
- **Actions:** Back to the description (its words kept) · Skip, use the defaults · Build with
  these (disabled until one question has an answer). An answer that cannot be sent — a choice
  that needs a line without one, more than 600 characters — is said under its card after the
  first try, as the describe form does.
- `OptionList` is the one fieldset of options: the track options in the builder's review step
  (`ReviewGenerate.tsx`) draw through it too.

## 14. Responsive Design

### 14.1 Breakpoint Usage

| Breakpoint | px | Primary use |
|---|---|---|
| (default) | — | Mobile layout: single column, full width |
| `sm:` | 640px | 2-column grids, constrained sheets (`sm:max-w-md`) |
| `md:` | 768px | Sidebar visible, 2–3 column layouts |
| `lg:` | 1024px | Full multi-column, full nav |

### 14.2 Mobile Adaptations

**Typography:** Day names use abbreviated form on mobile:
```tsx
<span className="hidden sm:block">{day}</span>      {/* "Monday" */}
<span className="sm:hidden">{DAY_SHORT[day]}</span>  {/* "Mon" */}
```

**Sheet width:** Always full-width on mobile, constrained at sm:
```tsx
className="w-full sm:max-w-md"
```

**Grid fallback:** a seven-column week does not fit a phone. Under `sm` Today's week
(`WeekOverview`) is `min-w-[40rem]` inside an `overflow-x-auto` strip that opens with today's
column in the middle; from `sm` up it is the plain grid. The page itself never scrolls sideways.

**Sidebar:** Hidden on mobile, replaced by topbar hamburger + overlay.

### 14.3 Mobile-First Rules

1. Style the mobile view first, enhance for larger screens with `sm:`, `md:`, `lg:`
2. Use `hidden md:flex` (not `md:flex hidden`) for desktop-only elements
3. Use `md:hidden` for mobile-only elements
4. `flex-col` default, `md:flex-row` when layout should change at desktop
5. Full-width inputs/buttons on mobile, auto-width at `sm:`

---

## 15. Icon System

All icons come from `lucide-react`, except a session's workout icon (§15.4). Sizing uses Tailwind's `size-*` shorthand (sets both width and height).

### 15.1 Size Convention

| Size | Use |
|---|---|
| `size-3` | Inline with `text-[10px]` text |
| `size-3.5` | Badge icons, tight metadata |
| `size-4` | Standard button icons, form icons |
| `size-5` | Medium emphasis icons |
| `size-6` | Feature icons within cards |
| `size-8` | Empty state decorative icons |
| `size-10` | Hero empty state icons |

### 15.2 Color Convention

Icons inherit `currentColor` by default, so they follow their parent's `text-*` class:

```tsx
{/* Icon inherits text-primary from parent */}
<span className="text-primary">
  <CheckCircle2 className="size-4" />
</span>

{/* Icon has its own color */}
<Dumbbell className="size-8 text-muted-foreground/40" />
```

### 15.3 Semantic Icon Vocabulary

| Icon | Meaning |
|---|---|
| `CheckCircle2` | Complete state |
| `Circle` | Incomplete / to-do |
| `Check` | Compact complete indicator (in day headers) |
| `RefreshCw` | Replace / regenerate |
| `Loader2` (+ `animate-spin`) | Loading |
| `ChevronLeft/Right` | Navigation |
| `ChevronDown/Up` | Expand/collapse |
| `X` | Close panel/dialog |
| `Wand2` | AI generation / magic action |
| `Dumbbell` | Rest day / workout placeholder |
| `Clock` | Duration |
| `GripVertical` | Drag handle |
| `ArrowRight` | Call to action / proceed |
| `Plus` | Add |
| `Trash2` | Delete |
| `Settings` | Configuration |

### 15.4 Session Workout Icon

A planned session leads with its workout icon — what its main exercise is — in
its modality's `hex` (§8.1): `<WorkoutIcon icon={session.icon} modality={session.modality} />`
(`components/icons/WorkoutIcon.tsx`). The server derives `icon` on every read
(`src/session_icon.py`, `data/commons/workout_icons.json`); the glyphs are
generated into `workoutIcons.generated.ts` by `tools/icons/gen_workout_icons.py`
(`--check` fails when it is stale), the same shapes the phone, both watches and
the widgets draw. Today there is one, `kettlebell`. A session without an icon
draws none and its `ModalityBadge` carries the rest; the badge stays on every
card either way, never as the header. Where there is no badge — Explore's philosophy
pages and the session browser — `ModalityMark` (§8.1) draws the modality's own icon in
its place, so every session has a mark; the describe document carries each session's
`icon` (`session_icon.for_archetype_record`). In Log ▸ Linking a linked workout shows
its session's icon. In the week overview's narrow columns the icon sits on its
own row above the name.

---

## 16. Implementation Checklist

The rules are §1.8's table: each row names the module that carries the rule and the test that
holds it. This list is the order to read a new or changed page in; every line is a row there.

### Before the content

- [ ] The page root is `Page`, its header `PageHeader` (the one `h1`), its sections `SubTabs`
      writing `?tab=` (§17).
- [ ] Loading, failed and empty each have their look before the content has one: `QueryState`
      or `loadPhase` with `LoadingState`, `FailedState` (Try again) and `EmptyState` (the way
      forward). A reload or its failure never replaces content on screen (§11).
- [ ] The scroller keeps its place: `useScrollRestore` on a page's own scroller, `ScrollPanel`
      for a tab's body (§11.10).

### What is on it

- [ ] Colour: "do this" is `primary`, done is `--done`, a verdict or notice is `good` / `warn` /
      `bad`, anything else is data with a name in a colour module (§8.12). No hex, no raw
      emerald, green, amber or red.
- [ ] No meaning by colour alone — a word or an icon beside it.
- [ ] A chart sits in `ChartFrame` with a summary from `lib/chartSummary.ts` and takes its
      entry from `useChartEntry()` (§12.1, §12.11).
- [ ] Numbers come from the server; the page lays them out.

### What can be done on it

- [ ] What is clicked is a `<button>` or a `<Link>`; nothing waits for a hover — a row's
      actions are in its "…" menu, `.reveal` only adds a pointer's shortcut (§11.10).
- [ ] An icon button has an `aria-label` and a `Tip`; never a `title`.
- [ ] Every action answers in place: `Button loading`, `DoneMark`, `announce()`. A toast only
      for an undo or a failed background save; `ConfirmDialog` for what cannot be undone
      (§11.5–§11.8).
- [ ] A drag has a keyboard path and a menu entry.

### How it moves

- [ ] No duration, easing or spring of its own: `lib/motion.ts`, `components/motion/`
      (`RollingNumber`, `TabPanels`, `Collapse`, `PresenceList`, `Stagger`) (§9, §11.9).
- [ ] Nothing loops; Reduce Motion is honoured by construction, not per component.

### Before it ships

- [ ] `npm run lint && npm run build && npx vitest run` — `test/designRules.test.ts` and
      `test/semanticContrast.test.ts` read the sources and the CSS.
- [ ] Looked at in the four themes, at desktop width and at 390 px (no sideways page scroll,
      a wide table or week scrolls in its own strip — §14.2), and once by keyboard alone.

---

## Appendix: Quick Reference

### The Most Common Patterns

**Semantic badge:**
```tsx
<span className="inline-flex items-center rounded-full border px-2 py-0.5 text-xs font-medium bg-sky-500/15 text-sky-400 border-sky-500/40">
  Aerobic Base
</span>
```

**Interactive card:**
```tsx
<motion.button
  whileHover={{ scale: 1.02 }}
  whileTap={{ scale: 0.98 }}
  className="w-full rounded-lg border bg-card p-3 text-left transition-shadow hover:shadow-sm hover:border-primary/50"
>
```

**Complete state:**
```tsx
className={isComplete
  ? 'border-emerald-500/30 bg-emerald-500/5 text-emerald-500'
  : 'border-border bg-card text-foreground'
}
```

**Page wrapper:**
```tsx
<motion.div
  key="page-name"
  initial={{ opacity: 0, y: 16 }}
  animate={{ opacity: 1, y: 0, transition: { duration: 0.25 } }}
  exit={{ opacity: 0, y: -8, transition: { duration: 0.15 } }}
  className="flex h-full flex-col overflow-hidden"
>
```

**Staggered list:**
```tsx
{items.map((item, i) => (
  <motion.div
    key={item.id}
    initial={{ opacity: 0, y: 8 }}
    animate={{ opacity: 1, y: 0, transition: { delay: i * 0.04, duration: 0.2 } }}
  >
    ...
  </motion.div>
))}
```

**Empty state:**
```tsx
<div className="flex flex-col items-center justify-center rounded-lg border border-dashed bg-card/50 p-12 text-center">
  <Icon className="size-8 text-muted-foreground/40 mb-2" />
  <p className="text-sm font-medium text-muted-foreground">Nothing here</p>
  <Button className="mt-4" onClick={action}>Do something</Button>
</div>
```

---

## 17. Tab Header Pattern

The "tab header" is the entire top row of a page — icon, page name, subtitle, sub-tabs, step indicators, and action buttons. Every primary tab must implement this pattern consistently so users develop reliable spatial expectations: identity is always top-left, navigation is always to its right, actions are always far right.

**The canonical model is the Dev Lab header.** All new pages and all refactored pages should match this specification.

### 17.1 Purpose and Scope

This pattern applies to every **primary tab** (top-level page reachable from the sidebar). It does not apply to:
- Detail views that navigate back to a parent (Session Detail, Workout Detail) — these use the back-nav pattern (§13)
- The Dashboard — see §17.9 for the Program View Header exception

### 17.2 One Component

A page does not write its header. `components/layout/PageHeader.tsx` is the row:

```tsx
<PageHeader
  icon={BarChart3}
  title="Analytics"
  tabs={<SubTabs id="analytics-tabs" label="Analytics sections" tabs={SUB_TABS} active={tab} onChange={setTab} />}
  actions={<Button …/>}
>
  {/* optional second row: the program's phase bar */}
</PageHeader>
```

It is a `<header>` with `border-b px-6 py-4 shrink-0`, and renders the page's only `h1`.
The first row wraps rather than overflows: a long program title, the tabs, the actions and
the week selector do not fit one row of a narrow window. `onBack` puts a flow's way back
before the icon (Preview).

### 17.3 Identity Block (Icon + Title)

- **Icon:** `size-5 text-primary`, Lucide, the page's sidebar icon. Decorative
  (`aria-hidden`).
- **Title:** `text-lg font-semibold`. The larger scales are for content titles (program
  names, workout names), not page chrome.
- **Title is the page's name** — "Log", "Profile", "Dev Lab". Program is the exception: its
  title is the program's.

### 17.4 Subtitle

`subtitle` is one short line under the title: a builder step's hint, the previewed
program's name. Most pages have none; a sentence that restates the icon and title is left
out.

### 17.5 Sub-tabs

`components/layout/SubTabs.tsx` is the only tab selector — there were six copies, one of
them with ARIA.

```tsx
<SubTabs id="log-tabs" label="Log sections" tabs={[{ id, label, Icon?, badge? }]} active={tab} onChange={setTab} />
```

- **Looks:** pills, `px-3 py-1 text-xs`; the selected one `text-primary` over a pill
  (`border-primary/40 bg-primary/15`) that **slides** to it (`layoutId`, `pillMotion`), so
  the eye follows the selection instead of finding it again.
- **Keyboard:** a `role="tablist"` with one tab stop; Left and Right move and wrap, Home
  and End jump (`nextTab`, tested). Selection follows focus.
- **Touch:** 44 px tall on a coarse pointer; the row scrolls sideways before it wraps.
- **The URL holds the tab** (`?tab=`), Profile included since 2026-11-11, so a link lands
  on a section and Back returns to it. The page's default tab leaves the parameter out.
- **The body** is `<TabPanels active order tabsId>` when it is only the panels (§11.9).
- A second selector may follow a hairline (Explore: views, then topics). The same component
  is the small switch inside a card (Program ▸ Overview's Sessions · Exercises).
- A *filter* chip (All · Workouts · Sessions) is not a tab: it narrows one list and keeps
  the chip look without the tablist.

### 17.6 Step Indicators (Wizard Flows)

Back and Next sit together at the right of the step's own column (`max-w-3xl`),
sticky at its foot inside the scroller — never in a full-width bar with one at
each far edge. The first step has no Back; the last step's action is its own.

For multi-step flows (Program Builder), replace sub-tabs with a step indicator pushed to the right:

```tsx
{/* after identity block */}
<span className="ml-auto text-xs text-muted-foreground">
  Step {currentStep} of {totalSteps}
</span>
```

Or dot indicators for ≤ 5 steps:

```tsx
<div className="ml-auto flex items-center gap-1.5">
  {Array.from({ length: totalSteps }, (_, i) => (
    <div
      key={i}
      className={cn(
        'size-1.5 rounded-full transition-colors',
        i < currentStep ? 'bg-primary' : 'bg-border'
      )}
    />
  ))}
</div>
```

Keep it small and muted — the step indicator orients, it doesn't dominate.

### 17.7 Action Buttons

Action buttons live at the far right, separated from navigation with `ml-auto` (or placed after a `flex-1` spacer if sub-tabs are also present):

```tsx
<div className="ml-auto flex items-center gap-1">
  <Button variant="ghost" size="icon" className="size-8">
    <SomeIcon className="size-4" />
  </Button>
</div>
```

- Always `variant="ghost" size="icon"` at `size-8` (32px) — stays compact in the header row
- Icon at `size-4` inside
- Only include actions that are genuinely page-level (not content-level). "Export", "Refresh", "Settings" — not "Add item" (that belongs in the content area).

**Layout when both sub-tabs and actions are present:**

```tsx
<div className="flex items-center gap-2 border-b px-6 py-4 shrink-0">
  <Icon className="size-5 text-primary" />
  <h1 className="text-lg font-semibold">Page Name</h1>
  {/* optional inline subtitle */}
  <span className="text-muted-foreground/50 text-xs">·</span>
  <span className="text-xs text-muted-foreground">subtitle</span>
  {/* sub-tabs pushed to center-right */}
  <div className="ml-4 flex gap-1">{/* pill tabs */}</div>
  {/* actions at far right */}
  <div className="ml-auto flex items-center gap-1">{/* icon buttons */}</div>
</div>
```

### 17.8 Per-Page Reference

Status as of 2026-10-01, after the information-architecture restructure
(`docs/information-architecture.md`). ✅ = matches the spec in code; ⚠️ = documented divergence.

| Page | Icon | Title | Inline subtitle | Sub-tabs | Actions | Status |
|---|---|---|---|---|---|---|
| **Home** | `House` | "Home" | None | None | None | ✅ — see §17.9 |
| **Program** | `CalendarDays` | Program name | None | Overview · Calendar · History (`?tab=`) | Share · Program settings (the gear: event date, temporary changes, Manage injuries, rebuild from tomorrow) · week selector (Calendar); "Start a new program" is content, at the bottom of Overview (§17.7) | ⚠️ two-row — the `PhaseBar` control strip, see below |
| **Log** | `ClipboardList` | "Log" | None | Linking (count) · Activity | Import (opens a sheet) | ✅ |
| **Analytics** | `BarChart3` | "Analytics" | None | Progress · Blocks · Load · Recovery (`?tab=`; `program` and `development` alias Progress and Blocks) | None (the period selector is content-level) | ✅ |
| **Explore** | `Compass` | "Explore" | None | Section pills **+** topic selector: Philosophies · Frameworks · Modalities · Archetypes · Exercises · Movements · Equipment · Standards | None | ✅ two-tier variant — see below |
| **Profile** | `User` | "Profile" | None | Athlete (incl. heart rate) · Equipment · Injuries · Schedule · Standards | None | ✅ |
| **Settings** | `Settings` | "Settings" | None | Connections · Account · Appearance (· Developer, dev builds) (`?tab=`) | None | ✅ — the OAuth callbacks land on `?tab=connections` |
| **Program Builder** | `Wand2` | Dynamic step title | None | None | "Step N of 4" (right) | ✅ wizard variant, at `/program/new` |
| **Method Builder** | `Sparkles` | "Describe your own method" · "Revise your method" · "Your method" | "A training method written for you, to build programs from" | None | None | ✅ at `/program/new/method` and `/program/new/method/:buildId`; a back link to the program builder opens the column |
| **Program Preview** | Back-nav + `ScanEye` | "Preview" / "Preview changes" | Methodology name | Overview · Calendar · Held back (`?tab=`) | Adjust · Start this program / Apply from week N | ✅ two-row like Program (the `PhaseBar` strip); `/program/preview`, the builder's last step and the profile's regenerate offer (`?mode=regenerate`) |
| **Dev Lab** | `Terminal` | "Dev Lab" | None | Pipeline Trace · Impact · Object Browser · Ontology · Model Interactions · Builder readiness · Builds | None | ✅ — dev builds and `dev` users |
| **Login** | — | "Training" | — | — | — | Exempt — pre-auth, centered card, outside app shell; returns to the page that sent it there (`lib/returnPath.ts`) |
| **Pair a watch** | `Watch` | "Pair a watch" | None | None | None | ✅ — `/pair?code=…`, the watch QR's target; not in the sidebar |
| **Session Detail** | Back-nav | Day/session context | — | — | — | Back-nav pattern, not tab header |
| **Workout Detail** | Back-nav | Workout type | — | — | — | Back-nav pattern |
| **Program History Detail** | Back-nav | Program name | — | — | — | Back-nav pattern (`/program/history/:versionId`) |
| **Not Found** | — | — | — | — | — | `EmptyState` with a Home action |

Retired pages: Bio Log (→ Analytics ▸ Recovery), Import Workouts (→ Log, with
Import as a sheet), Exercises and Philosophies (both duplicated by Explore
topics; their routes redirect), Program History as a page (→ Program ▸ History).

**On the two-row header (Program).** §17.2 says a primary header is always one
row. Program breaks it to host the `PhaseBar` — a strip that orients the
page's own content. The rule holds for the *identity row*; the strip below is
content-scoped chrome:

```tsx
<div className="border-b px-6 py-4 space-y-3 shrink-0">
  <div className="flex items-center gap-2">{/* identity row — §17.2 exactly */}</div>
  <PhaseBar … />                                 {/* control strip */}
</div>
```

**Use it only for controls that filter or navigate the page's own content.**
Page-level actions still belong in the identity row per §17.7.

**Two-tier navigation (Explore).** Explore carries *two* levels of sub-tab — section pills (Explorer / Ontology), then a topic selector within the Explorer section — and stays on one row using `gap-3 flex-wrap` with `shrink-0` on each group:

```tsx
<div className="flex items-center gap-3 border-b px-6 py-4 shrink-0 flex-wrap">
  <Compass className="size-5 text-primary shrink-0" />
  <h1 className="text-lg font-semibold shrink-0">Explore</h1>
  <div className="flex gap-1 shrink-0">{/* tier 1: section pills */}</div>
  {section === 'explorer' && (
    <>
      <div className="w-px h-4 bg-border/60 shrink-0" />   {/* tier separator */}
      <TopicSelector active={topic} onChange={handleTopicChange} />
    </>
  )}
</div>
```

This is a legitimate third variant, not a violation. The rules it follows: `gap-3` (not `gap-2`) because two tab groups need more air between them than an icon needs from its title; `shrink-0` on every group so tabs never compress into illegibility; `flex-wrap` as the overflow behavior of last resort; and the second tier appears **conditionally**, only when its parent section is active — never two permanent tab rows.

**The `w-px h-4 bg-border/60` hairline is the established tier separator.** It appears in Explore, Program, Log and Analytics. Use it wherever a header holds two distinct control groups.

**Sub-tabs are URL-driven where another page links to them.** Program, Log and
Analytics read `?tab=` (Home's cards land on `/analytics?tab=progress` — Progress
takes `exercise` | `measure` and `metric` too, the chart's selection — the
`/bio` redirect on `?tab=recovery`, the builder's Rebuild dialog on
`/program?tab=history`). A sub-tab nobody deep-links to may stay in local state.

**On Dev Lab.** It remains the reference implementation for the header pattern, and carries the standard §9.1 page transition — so it is a valid whole-page reference. It exists in dev builds and for `dev` users.

**Login is exempt.** It renders pre-auth, outside `RootLayout` and outside the router's `AnimatePresence`, so it has no sibling to transition against. It uses a centered card rather than a tab header. Intentional, not a gap.

### 17.9 Home: Standard Header, No Sub-tabs

Home (`pages/Dashboard.tsx`, route `/`) uses the standard tab header — a `House`
icon, an h1 reading "Home" (the program settings sheet moved to Program's header on
2026-12-02) — and **no sub-tabs**. It had Week · Analytics · Progress until 2026-10-01; the
Analytics tab described the program's *shape* and moved to Program ▸ Overview
(priority mix beside the phases and volume), and the Progress tab was the whole
progression review and moved to Analytics ▸ Progress. Home keeps compact cards
whose entire surface opens those destinations (`ProgressWidget`,
`ReadinessWidget`; `AdherenceWidget` carries two links, Scorecard and Every block), which is the §6.9-style rule the iOS
design system states explicitly: a card that navigates says so.

```tsx
<div className="flex items-center gap-2 border-b px-6 py-4 shrink-0">
  <House className="size-5 text-primary" />
  <h1 className="text-lg font-semibold">Home</h1>
  <div className="ml-auto">
    <ProgramSettingsSheet program={program} />
  </div>
</div>
```

**Program identity stays in the content area.** The program name renders as
`h1 text-2xl font-bold tracking-tight` at the top of the content, with the week
selector beneath it — instance context scrolls with the instance it describes;
the header is page identity only. The h1 exists because the sidebar is hidden on
mobile (§14.2), where it is the only page identity present.

Home is the one page that mixes blocks on purpose: today's session with the
side panel, the week strip, readiness with the check-in, a Suggestions card
that renders only when workouts are waiting for a match decision, and the
compact development and progression cards. The "Program View Header" variant
stays retired: pages dedicated to one instance use the standard header with the
instance name as title, or the back-nav pattern.
