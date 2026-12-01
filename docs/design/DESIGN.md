---
name: "JobPilot AI Design System"
description: "A crisp, high-trust editorial-technical design system for JobPilot AI, built around cobalt ink, tonal slate surfaces, and clear semantic match/verification signals."
---

## Overview

JobPilot AI is a single-user personal job search copilot for evaluating job fit, preparing fact-checked application drafts, practicing interviews, and tracking a manual application pipeline. The interface balances analytical clarity with calm editorial breathing room so dense job descriptions, multi-factor score breakdowns, and AI-generated drafts remain scannable and trustworthy.

The visual language pairs **Corporate / Modern** precision with **Minimalism**: off-white tonal surfaces, generous whitespace, crisp hairline outlines, and explicit semantic badges that clearly distinguish code-computed match scores from AI-generated drafts and fact-check warnings.

## Colors

The palette is anchored by a deep **Cobalt Ink** primary (`#00288E` / `#1E40AF`) that conveys reliability and focus, paired with cool slate-tinted neutral surfaces (`#FBF8FF` to `#E3E1EB`) and a warm terracotta tertiary (`#611E00`) for occasional emphasis. Semantic status tokens (`success`, `warning`, `info`, `error`) are reserved strictly for match recommendation bands, fact-check validation banners, and pipeline states—never for decoration.

- **Primary:** Cobalt Ink for primary actions, active navigation, and match score highlights.
- **Secondary:** Muted slate-indigo for supporting controls, metadata chips, and secondary actions.
- **Success / Warning / Error / Info:** Semantic state tokens for `priority` (≥85), `recommended` (≥70), `normal` (≥50), `low` (<50) match bands, approved drafts, and fact-check warnings.

```yaml
colors:
  success: "#146C2E"
  on-success: "#FFFFFF"
  success-container: "#D1F7DC"
  on-success-container: "#0B461B"
  warning: "#8A4B00"
  on-warning: "#FFFFFF"
  warning-container: "#FFE8CC"
  on-warning-container: "#572E00"
  info: "#1E40AF"
  on-info: "#FFFFFF"
  info-container: "#DDE1FF"
  on-info-container: "#001453"
  light:
    primary: "#00288E"
    on-primary: "#FFFFFF"
    primary-container: "#1E40AF"
    on-primary-container: "#FFFFFF"
    secondary: "#525C87"
    on-secondary: "#FFFFFF"
    secondary-container: "#C3CCFE"
    on-secondary-container: "#242E56"
    tertiary: "#611E00"
    on-tertiary: "#FFFFFF"
    tertiary-container: "#872D00"
    on-tertiary-container: "#FFFFFF"
    error: "#BA1A1A"
    on-error: "#FFFFFF"
    error-container: "#FFDAD6"
    on-error-container: "#93000A"
    background: "#FBF8FF"
    on-background: "#1A1B22"
    surface: "#FBF8FF"
    surface-dim: "#DAD9E3"
    surface-bright: "#FBF8FF"
    surface-container-lowest: "#FFFFFF"
    surface-container-low: "#F4F2FC"
    surface-container: "#EEEDF7"
    surface-container-high: "#E8E7F1"
    surface-container-highest: "#E3E1EB"
    on-surface: "#1A1B22"
    surface-variant: "#E1E1F2"
    on-surface-variant: "#444653"
    outline: "#757684"
    outline-variant: "#C4C5D5"
    inverse-surface: "#2F3037"
    inverse-on-surface: "#F1F0FA"
    inverse-primary: "#B8C4FF"
  dark:
    primary: "#B8C4FF"
    on-primary: "#002584"
    primary-container: "#1E40AF"
    on-primary-container: "#FFFFFF"
    secondary: "#BBC4F6"
    on-secondary: "#242E56"
    secondary-container: "#3B446E"
    on-secondary-container: "#DDE1FF"
    tertiary: "#FFB59A"
    on-tertiary: "#5A1B00"
    tertiary-container: "#872D00"
    on-tertiary-container: "#FFFFFF"
    error: "#FFB4AB"
    on-error: "#690005"
    error-container: "#93000A"
    on-error-container: "#FFDAD6"
    background: "#12131A"
    on-background: "#E3E1EB"
    surface: "#12131A"
    surface-dim: "#12131A"
    surface-bright: "#383940"
    surface-container-lowest: "#0D0E14"
    surface-container-low: "#1A1B22"
    surface-container: "#1E1F26"
    surface-container-high: "#282A31"
    surface-container-highest: "#33343C"
    on-surface: "#E3E1EB"
    surface-variant: "#444653"
    on-surface-variant: "#C4C5D5"
    outline: "#8E909F"
    outline-variant: "#444653"
    inverse-surface: "#E3E1EB"
    inverse-on-surface: "#2F3037"
    inverse-primary: "#3755C3"
```

## Typography

A three-role typographic hierarchy balances geometric authority in headings with crisp neo-grotesque legibility in dense job descriptions and tabular precision for scores and API metrics:

- **Headline (`Afacad Flux`):** Geometric sans with clean proportions for page titles, section headers, and large match scores.
- **Body (`Instrument Sans`):** High-legibility neo-grotesque for job descriptions, AI drafts, form inputs, and navigation labels.
- **Mono (`Source Code Pro`):** Monospace for match score figures, token/latency metrics, timestamps, and skill/code references.

```yaml
typography:
  display-lg:
    fontFamily: "Afacad Flux"
    fontSize: 40px
    fontWeight: 700
    lineHeight: 44px
    letterSpacing: -0.5px
  display-lg-mobile:
    fontFamily: "Afacad Flux"
    fontSize: 30px
    fontWeight: 700
    lineHeight: 36px
    letterSpacing: -0.25px
  headline-lg:
    fontFamily: "Afacad Flux"
    fontSize: 28px
    fontWeight: 600
    lineHeight: 34px
    letterSpacing: -0.25px
  headline-md:
    fontFamily: "Afacad Flux"
    fontSize: 22px
    fontWeight: 600
    lineHeight: 28px
    letterSpacing: 0px
  title-lg:
    fontFamily: "Instrument Sans"
    fontSize: 18px
    fontWeight: 600
    lineHeight: 24px
    letterSpacing: 0px
  title-md:
    fontFamily: "Instrument Sans"
    fontSize: 16px
    fontWeight: 600
    lineHeight: 22px
    letterSpacing: 0px
  body-lg:
    fontFamily: "Instrument Sans"
    fontSize: 16px
    fontWeight: 400
    lineHeight: 24px
    letterSpacing: 0px
  body-md:
    fontFamily: "Instrument Sans"
    fontSize: 14px
    fontWeight: 400
    lineHeight: 21px
    letterSpacing: 0px
  body-sm:
    fontFamily: "Instrument Sans"
    fontSize: 12px
    fontWeight: 400
    lineHeight: 18px
    letterSpacing: 0px
  label-lg:
    fontFamily: "Instrument Sans"
    fontSize: 14px
    fontWeight: 600
    lineHeight: 20px
    letterSpacing: 0.1px
  label-md:
    fontFamily: "Instrument Sans"
    fontSize: 12px
    fontWeight: 600
    lineHeight: 16px
    letterSpacing: 0.2px
  label-sm:
    fontFamily: "Instrument Sans"
    fontSize: 11px
    fontWeight: 600
    lineHeight: 14px
    letterSpacing: 0.3px
  mono-md:
    fontFamily: "Source Code Pro"
    fontSize: 13px
    fontWeight: 500
    lineHeight: 18px
    letterSpacing: 0px
```

## Layout & Spacing

Desktop-first application shell with a persistent left navigation rail (`240px`) and a fluid main content area capped at `1280px` max width. On mobile viewports (`< 768px`), the navigation rail collapses into a top bar with a slide-over menu and multi-column grids collapse to single-column stacks. Spacing follows a strict `4px` / `8px` grid.

```yaml
spacing:
  gutter-xs: 4px
  gutter-sm: 8px
  gutter-md: 16px
  gutter-lg: 24px
  gutter-xl: 32px
  section: 40px
  page-margin: 24px
```

## Elevation & Depth

Hierarchy relies on **tonal surface layering** paired with **low-contrast hairline outlines** (`outline-variant` at 1px) rather than heavy drop shadows. Primary cards sit on `surface-container-lowest` (`#FFFFFF`) over the `surface` (`#FBF8FF`) canvas. Secondary recessed panels (such as AI draft previews or collapsible job descriptions) use `surface-container-low` (`#F4F2FC`) without extra borders.

## Shapes

Crisp, structured geometry with moderate corner rounding: `12px` (`md`) for primary cards and panels, `8px` (`DEFAULT`) for buttons and inputs, `4px` (`sm`) for inner progress bars, and `9999px` (`full`) for status pills and skill chips. When nesting elements inside padded cards, step inner radii down by one level.

```yaml
rounded:
  sm: 4px
  DEFAULT: 8px
  md: 12px
  lg: 16px
  xl: 24px
  full: 9999px
```

## Motion & Micro-interaction

Motion is crisp and functional. Interactive state transitions (button hovers, tab switches, chip toggles) resolve in `100ms` (`ease-out`). Panel expansions and modal entrances decelerate over `220ms`, while exits complete in `150ms`. Long-running AI operations (10–120 s) must show explicit in-progress indicators and disabled button states without blocking navigation.

```yaml
motion:
  state-change:
    duration: 100ms
    delay: 0ms
    timingFunction: ease-out
  surface-enter:
    duration: 220ms
    delay: 0ms
    timingFunction: cubic-bezier(0.2, 0, 0, 1)
  surface-exit:
    duration: 150ms
    delay: 0ms
    timingFunction: cubic-bezier(0.3, 0, 1, 1)
```

## Voice & Content Strategy

- **Tone of voice:** Direct, candid, and grounded in evidence. Never hype or overpromise ("AI Draft — review before copying", never "Ready to submit!").
- **Capitalisation:** Sentence case across headings, navigation items, buttons, and status chips.
- **Terminology:** Use fixed domain terms: `Shortlist`, `Analyze`, `Prepare application`, `Approve drafts`, `Fact-check warning`, `Practice interview`.
- **Action labels:** Verb-first phrases naming the outcome (`Analyze match`, `Force fresh analysis`, `Prepare application`, `Copy cover letter`, `Evaluate answer`).
- **States:** Empty states explain what unlocks the section (`Analyze the job first to generate tailored drafts`). Error states surface the backend `detail` message verbatim and offer retry on `502`.
- **Numbers & dates:** All scores (`0–100`), breakdown points (`36/40`), and percentages use `tabular-nums`. Missing rates render as `–`, never `0`.

## Components

Component implementations live as individual HTML sticker sheet files in
`components/`. Each file contains the canonical, styled HTML components with
`<!-- COMPONENT: name -->` comment markers. Read each file before use.

- **Banner** → `@components/banner.html` — `banner-info`, `banner-with-action`, `banner-dismissible`
- **Button** → `@components/button.html` — `button-primary`, `button-icon`, `button-with-icon`
- **Card** → `@components/card.html` — `card-elevated`, `card-action`, `card-interactive`, `card-interactive-2`
- **Chip** → `@components/chip.html` — `chip-action`, `chip-input`, `chip-with-icon`
- **Tabs** → `@components/tabs.html` — `tabs-horizontal`, `tabs-with-icon`

