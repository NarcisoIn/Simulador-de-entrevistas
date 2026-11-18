---
name: Simulador de Entrevistas
colors:
  surface: '#f5fbf7'
  surface-dim: '#d5dbd8'
  surface-bright: '#f5fbf7'
  surface-container-lowest: '#ffffff'
  surface-container-low: '#eff5f1'
  surface-container: '#e9efec'
  surface-container-high: '#e4eae6'
  surface-container-highest: '#dee4e0'
  on-surface: '#171d1b'
  on-surface-variant: '#40484b'
  inverse-surface: '#2c3230'
  inverse-on-surface: '#ecf2ee'
  outline: '#71787b'
  outline-variant: '#c0c8cb'
  surface-tint: '#356574'
  primary: '#104554'
  on-primary: '#ffffff'
  primary-container: '#2d5d6c'
  on-primary-container: '#a5d4e6'
  inverse-primary: '#9ecedf'
  secondary: '#57605b'
  on-secondary: '#ffffff'
  secondary-container: '#dbe5de'
  on-secondary-container: '#5d6661'
  tertiary: '#11492b'
  on-tertiary: '#ffffff'
  tertiary-container: '#2c6141'
  on-tertiary-container: '#a1dab2'
  error: '#ba1a1a'
  on-error: '#ffffff'
  error-container: '#ffdad6'
  on-error-container: '#93000a'
  primary-fixed: '#baeafc'
  primary-fixed-dim: '#9ecedf'
  on-primary-fixed: '#001f27'
  on-primary-fixed-variant: '#1a4d5b'
  secondary-fixed: '#dbe5de'
  secondary-fixed-dim: '#bfc9c2'
  on-secondary-fixed: '#151d1a'
  on-secondary-fixed-variant: '#404944'
  tertiary-fixed: '#b6f0c6'
  tertiary-fixed-dim: '#9bd3ac'
  on-tertiary-fixed: '#00210f'
  on-tertiary-fixed-variant: '#1a5032'
  background: '#f5fbf7'
  on-background: '#171d1b'
  surface-variant: '#dee4e0'
typography:
  headline-xl:
    fontFamily: Lexend
    fontSize: 32px
    fontWeight: '600'
    lineHeight: 40px
    letterSpacing: -0.02em
  headline-xl-mobile:
    fontFamily: Lexend
    fontSize: 26px
    fontWeight: '600'
    lineHeight: 34px
    letterSpacing: -0.01em
  headline-lg:
    fontFamily: Lexend
    fontSize: 24px
    fontWeight: '600'
    lineHeight: 32px
    letterSpacing: -0.01em
  headline-md:
    fontFamily: Lexend
    fontSize: 20px
    fontWeight: '600'
    lineHeight: 28px
    letterSpacing: 0em
  headline-sm:
    fontFamily: Lexend
    fontSize: 16px
    fontWeight: '600'
    lineHeight: 24px
    letterSpacing: 0em
  body-lg:
    fontFamily: Source Sans 3
    fontSize: 18px
    fontWeight: '400'
    lineHeight: 28px
  body-md:
    fontFamily: Source Sans 3
    fontSize: 16px
    fontWeight: '400'
    lineHeight: 24px
  body-sm:
    fontFamily: Source Sans 3
    fontSize: 14px
    fontWeight: '400'
    lineHeight: 20px
  label-code-md:
    fontFamily: JetBrains Mono
    fontSize: 14px
    fontWeight: '500'
    lineHeight: 20px
  label-code-sm:
    fontFamily: JetBrains Mono
    fontSize: 12px
    fontWeight: '500'
    lineHeight: 16px
rounded:
  sm: 0.125rem
  DEFAULT: 0.25rem
  md: 0.375rem
  lg: 0.5rem
  xl: 0.75rem
  full: 9999px
spacing:
  gutter: 1.5rem
  gutter-mobile: 1rem
  margin: 2rem
  margin-mobile: 1rem
  space-xs: 0.25rem
  space-sm: 0.5rem
  space-md: 1rem
  space-lg: 1.5rem
  space-xl: 2rem
  space-2xl: 3rem
---

## Brand & Style

The design system is constructed for Mexican Computer Science graduates preparing for demanding technical evaluations. Its core philosophy rejects the ephemeral noise of contemporary "AI" SaaS aesthetics—eliminating iridescent gradients, glowing aura rings, purple-hued accents, rounded floating glass cards, and anthropomorphic robot metaphors. 

Instead, the experience mirrors the discipline of an archival tool, a Swiss institution, or an uncompromising developer environment (such as GOV.UK, Linear's focus modes, or classic structural terminal documentation). It prioritizes focus, typographic authority, and deterministic interface feedback to lower cognitive load during high-stakes interview simulations. 

Key attributes:
- **Utilitarian & Honest:** Every visible line or border provides structural orientation. Decoration without informational value is excluded.
- **Calm Rigor:** Muted parchment-gray backgrounds alleviate optical fatigue during extended algorithmic sessions.
- **Deterministic Hierarchy:** A singular petrol accent directs flow, while semantic states rely on muted, pigment-grounded status tones.
- **Respect for Labor:** Interface language strictly enforces standard sentence case, rejecting aggressive microcopy, forced urgency, and performative badges.

## Colors

The palette operates under a calibrated light theme optimized for reading density and extended technical scrutiny. 

### Core Palette
- **Canvas Base (`#F4F5F2`):** A warm, low-glare mineral substrate that anchors the entire workspace.
- **Surface Pure (`#FFFFFF`):** High-focus workspaces, active panels, and code execution windows.
- **Subtle Surface / Hover (`#EAECE7`):** Table row alternates, tertiary interaction states, toolbars, and inactive step indicators.
- **Structural Divider (`#D5D9D2`):** Primary 1px demarcation for card perimeters, split-pane separators, and data tables.
- **Input Border / Prominent Line (`#8C948E`):** Distinct boundaries for interactive form controls, inactive tabs, and segmented toggles.
- **Deep Petrol Blue (`#2D5D6C`):** The solitary functional accent. Used exclusively for primary buttons, active indicator lines, text links, and key focus rings. Paired strictly with `#FFFFFF` text.

### Typography & Ink
- **Primary Ink (`#1C2220`):** High-contrast graphite black for body prose, code solutions, headings, and input values.
- **Secondary Ink (`#59625D`):** Subdued sage-slate for metadata, labels, prompt descriptors, timestamps, and column headers.

### Semantic Tones
All status colors are grounded, desaturated, and avoid neon saturation:
- **Success (`#3A6F4E`):** Test cases passed, system checks cleared, baseline progress.
- **Warning (`#8A5E14`):** Time budget threshold approaching, complexity warnings.
- **Error / Failure (`#A13A32`):** Test execution failures, broken runtime constraints, syntax errors.

## Typography

The typographic hierarchy balances structural engineering clarity with high human readability.

- **Headings (`Lexend`):** Rendered strictly at weight 600 (Semibold). Lexend provides balanced letterforms engineered to enhance reading speed without visual gimmicks. Always set in natural sentence case; uppercase transforms are forbidden.
- **Body & Controls (`Source Sans 3`):** Clean, stable humanist grotesque. Base reading size is set to 16px with an uncompressed 1.5 line height (`24px`). It stays legible over lengthy problem descriptions and feedback summaries.
- **Technical & Metadata (`JetBrains Mono`):** Dedicated to technical interview context—code snippets, complexity classifications (e.g., `O(n log n)`), parameter definitions, terminal output, and time metrics.

Letterforms prioritize left alignment across all screens. Text is never justified, and line lengths for problem statements are hard-capped at 72 characters to maintain focus.

## Layout & Spacing

The layout model is constructed on an exact 8px base rhythm (`0.5rem = 8px`), supporting a dense yet unhurried workspace. 

### Desktop Architecture (IDE & Assessment View)
- **Grid Structure:** Split-pane utilitarian arrangement (default 40% problem statement / 60% code editor & feedback pane) housed inside a container with a max width of 1440px or spanning 100vw for active full-screen interview simulations.
- **Column System:** 12-column structured grid when in dashboard and analytical history modes, using 24px (`1.5rem`) gutters and 32px (`2rem`) page margins.
- **Panel Insets:** Internal padding inside workspace surfaces is consistently 24px (`1.5rem`), keeping content grouped without feeling cramped.

### Mobile & Responsive Reflow
- **Breakpoints:** Mobile (< 768px), Tablet (768px - 1024px), Desktop (> 1024px).
- **Behavior:** The desktop dual-pane view converts into a stacked tab interface on mobile screens (`Consigna`, `Editor`, `Resultados`). Outer margins contract to 16px (`1rem`).
- Left-alignment is uncompromising across all form factors. Interactive elements stack systematically rather than centering.

## Elevation & Depth

This system intentionally rejects dropped shadows, ambient colored blurs, and pseudo-3D elevations. Visual layering is managed through flat, precise 1px architectural lines and deliberate surface contrast.

- **Primary Elevation (Canvas to Surface):** Panels (`#FFFFFF`) sit directly against the substrate (`#F4F5F2`), bounded by a crisp 1px solid border of `#D5D9D2`.
- **Secondary Division:** Internal toolbars, splitters, table headers, and status segments use 1px dividers in `#D5D9D2`.
- **Form Boundaries:** Interactive editable elements use a firmer border tone (`#8C948E`) to communicate affordance without needing shadows.
- **Focus & Selection:** Focus states never use soft blurred drop shadows. They utilize a distinct 2px solid `#2D5D6C` offset outline (1px spacing from element edge) or an inset highlight.
- **Modals & Overlays:** When critical dialogs (such as submission confirmation or audio-video setup) appear, they rely on a crisp `#FFFFFF` container with a 1px `#8C948E` perimeter, placed over an `#1C2220` veil with 40% opacity (no blur).

## Shapes

Shapes communicate functional utility and architectural stability. Roundedness is intentionally restrained:

- **Small Components (Buttons, Input Fields, Badges, Chips):** Fixed radius of `6px`. This creates a clean, approachable, but disciplined edge without looking circular or toy-like.
- **Major Structural Panels (Code Canvas, Question Card, Feedback Module):** Fixed radius of `10px`. Delivers subtle distinction between the global window frame and actionable working regions.
- **Inner Toolbars & Table Cells:** Sharp interior corners (`0px`) when nested flush against the parent container boundary.

## Components

### Buttons
- **Primary:** Background `#2D5D6C`, text `#FFFFFF`, border none, radius 6px. Padding: 10px 18px. Font: Source Sans 3, weight 600. Hover: `#234955`. Active: `#1B3943`.
- **Secondary / Outlined:** Background `#FFFFFF`, text `#1C2220`, 1px solid border `#8C948E`, radius 6px. Hover: background `#EAECE7`.
- **Tertiary / Subtle:** Background transparent, text `#59625D`, no border. Hover: text `#1C2220`, background `#EAECE7`.
- Primary actions are placed at the bottom-left or top-left of control bars according to natural reading order.

### Inputs & Select Fields
- Base height: 40px. Surface: `#FFFFFF`. Border: 1px solid `#8C948E`. Radius: 6px. Text: `#1C2220` (16px).
- Placeholder: `#59625D`. Focus: 2px solid `#2D5D6C` outline with 1px offset.
- Always accompanied by persistent top-aligned field labels in Source Sans 3 (14px, weight 600, `#1C2220`). Sentence case only.

### Chips & Badges
- Background `#EAECE7`, border: 1px solid `#D5D9D2`, radius: 6px. Padding: 4px 8px.
- Typography: JetBrains Mono, 12px, weight 500, color `#1C2220`.
- Semantic Status Chips:
  - *Pass:* Background `#EBF3EE`, border `#3A6F4E`, text `#3A6F4E`.
  - *Warn:* Background `#F9F4EB`, border `#8A5E14`, text `#8A5E14`.
  - *Fail:* Background `#F9ECEB`, border `#A13A32`, text `#A13A32`.

### Cards & Container Panels
- Surface: `#FFFFFF`. Border: 1px solid `#D5D9D2`. Radius: 10px. Padding: 24px.
- Section headers within cards use Lexend Semibold 16px or 20px, separated by a 1px solid `#D5D9D2` divider spanning the entire card width.

### Checkboxes & Radios
- Size: 18px by 18px. Border: 1.5px solid `#8C948E`. Checkbox radius: 4px; Radio radius: 50%.
- Checked state: Background `#2D5D6C` with white checkmark/dot. Focus: offset indicator in `#2D5D6C`.

### Data Tables & Lists
- Row borders: 1px solid bottom divider `#D5D9D2`. No vertical cell lines.
- Header row: Background `#F4F5F2`, text `#59625D`, JetBrains Mono 12px uppercase tracking, text-align left.
- Row hover: Background `#EAECE7`. Padding: 12px 16px per row.

### Code & Terminal Blocks
- Dedicated surface `#FFFFFF` or subtle `#F4F5F2` inset with 1px border `#D5D9D2`.
- Text: JetBrains Mono 14px, line height 22px. Gutter showing line numbers in `#59625D` with an explicit right divider.

### Icons
- Strictly stroke-based icons with 1.5px line weight. Color matches adjacent text (`#1C2220` or `#59625D`).
- Icons must never stand in isolation for primary interactions; they must be paired with clear text labels in natural sentence case.