---
version: alpha
name: Pinterest
description: |
  Pinterest's design system embraces a clean, minimalist aesthetic with bold,
  confident use of the brand's signature red accent. The visual personality
  balances inspiring aspirational content with intuitive, uncluttered
  navigation. Rich typography hierarchy and generous whitespace create a
  welcoming, gallery-like experience that prioritizes user creativity and
  discovery. The system employs a predominantly white and neutral canvas with
  strategic color blocking through the red accent, creating focal points that
  draw attention to calls-to-action and key brand moments. The overall mood is
  sophisticated yet approachable, blending modern simplicity with warmth.
source:
  url: "https://pinterest.com"
  pagesAnalyzed: 1
  extractedAt: 2026-11-26
  tokensMeasured: true
colors:
  primary: "#FFFFFF"
  accent: "#E60023"
  canvas: "#757570"
  surface-alt: "#000000"
  on-primary: "#000000"
  ink: "#FFFFFF"
  body: "#000000"
  muted: "#211922"
  error: "#DD0E0E"
  accent-1: "#2B48D4"
  neutral-1: "#62625B"
  neutral-2: "#E5E5E0"
typography:
  display-xl:
    fontFamily: "Pin Sans"
    fontSize: 70px
    fontWeight: 600
    letterSpacing: 0px
  display-lg:
    fontFamily: "Pin Sans"
    fontSize: 50px
    fontWeight: 700
    letterSpacing: 0px
  display-md:
    fontFamily: "Pin Sans"
    fontSize: 48px
    fontWeight: 900
    lineHeight: 1.1
    letterSpacing: -0.5px
  heading-lg:
    fontFamily: "Pin Sans"
    fontSize: 38px
    fontWeight: 700
    letterSpacing: 0px
  heading-md:
    fontFamily: "Pin Sans"
    fontSize: 36px
    fontWeight: 900
    lineHeight: 1.1
    letterSpacing: -0.5px
  heading-sm:
    fontFamily: "Pin Sans"
    fontSize: 32px
    fontWeight: 700
    lineHeight: 1.05
    letterSpacing: -0.5px
  heading-xs:
    fontFamily: "Pin Sans"
    fontSize: 28px
    fontWeight: 700
    lineHeight: 1.1
    letterSpacing: -0.5px
  body-xl:
    fontFamily: "Pin Sans"
    fontSize: 24px
    fontWeight: 400
    lineHeight: 1.15
    letterSpacing: 0px
  body-lg:
    fontFamily: "Pin Sans"
    fontSize: 20px
    fontWeight: 400
    lineHeight: 1.4
    letterSpacing: 0px
  body-lg-strong:
    fontFamily: "Pin Sans"
    fontSize: 20px
    fontWeight: 700
    lineHeight: 1.4
    letterSpacing: 0px
  body-md:
    fontFamily: "Pin Sans"
    fontSize: 16px
    fontWeight: 400
    lineHeight: 1.4
    letterSpacing: 0px
  body-sm:
    fontFamily: "Pin Sans"
    fontSize: 14px
    fontWeight: 400
    letterSpacing: 0px
  button-md:
    fontFamily: "Pin Sans"
    fontSize: 16px
    fontWeight: 500
    lineHeight: 1.2
    letterSpacing: 0px
  button-md-strong:
    fontFamily: "Pin Sans"
    fontSize: 16px
    fontWeight: 700
    lineHeight: 1.4
    letterSpacing: 0px
  caption-xs:
    fontFamily: "Pin Sans"
    fontSize: 12px
    fontWeight: 400
    lineHeight: 1.5
    letterSpacing: 0px
  caption-xs-strong:
    fontFamily: "Pin Sans"
    fontSize: 12px
    fontWeight: 500
    lineHeight: 1.3
    letterSpacing: 0px
rounded:
  none: 0px
  xs: 12px
  sm: 16px
  full: 9999px
spacing:
  xxs: 4px
  xs: 8px
  sm: 12px
  md: 16px
  lg: 20px
  xl: 24px
  xxl: 32px
  xxxl: 36px
  section: 40px
  band: 64px
borderWidths:
  thin: 1px
shadows:
  sm: "rgba(0, 0, 0, 0.2) 0px 3px 12px 0px"
elevationStrategy: single-tier
themes:
  derived: light   # the other theme is the site's measured palette
  light:
    bg: "#FEF8F9"
    surface: "#F4EEEF"
    surfaceRaised: "#ECE7E8"
    text: "#1C1012"
    textMuted: "#706769"
    border: "#DAD5D6"
    accent: "#E60023"
    accentFg: "#FFFFFF"
    focusRing: "#E60023"
    elevation: shadow
  dark:
    bg: "#757570"
    surface: "#000000"
    surfaceRaised: "#141414"
    text: "#FFFFFF"
    textMuted: "#000000"
    border: "#868681"
    accent: "#FFC7D0"
    accentFg: "#000000"
    focusRing: "#E60023"
    elevation: "border+surface"
gradients:
  - context: hero
    kind: linear
    value: "linear-gradient(rgb(246, 246, 243), rgba(246, 246, 243, 0))"
  - context: section
    kind: linear
    value: "linear-gradient(rgba(0, 0, 0, 0), rgba(0, 0, 0, 0.4))"
  - context: section
    kind: linear
    value: "linear-gradient(rgb(246, 246, 243) 0%, rgba(246, 246, 243, 0) 100%)"
components:
  button-filled:
    textColor: "{colors.body}"
    height: 48px
    padding: "8px 16px 8px 16px"
    fontSize: 12px
    fontFamily: "Pin Sans"
    fontWeight: 400
    rounded: "{rounded.sm}"
    backgroundColor: "{colors.accent}"
  button-filled-2:
    textColor: "{colors.body}"
    height: 48px
    padding: "8px 16px 8px 16px"
    fontSize: 12px
    fontFamily: "Pin Sans"
    fontWeight: 400
    rounded: "{rounded.sm}"
    backgroundColor: "{colors.neutral-2}"
  button-outline:
    textColor: "{colors.body}"
    border: "1px solid rgb(145, 145, 140)"
    height: 48px
    padding: "12px 44px 12px 16px"
    fontSize: 12px
    fontFamily: "Pin Sans"
    fontWeight: 400
    rounded: "{rounded.sm}"
    backgroundColor: "{colors.primary}"
  button-text:
    textColor: "{colors.body}"
    height: 48px
    padding: "8px 16px 8px 16px"
    fontSize: 12px
    fontFamily: "Pin Sans"
    fontWeight: 400
    rounded: "{rounded.sm}"
    backgroundColor: "{colors.primary}"
  button-icon:
    textColor: "{colors.body}"
    height: 48px
    fontSize: 12px
    fontFamily: "Pin Sans"
    fontWeight: 400
    backgroundColor: "rgba(255, 255, 255, 0)"
  badge-text:
    textColor: "{colors.muted}"
    height: 48px
    fontSize: 12px
    boxShadow: "rgba(0, 0, 0, 0.2) 0px 3px 12px 0px"
    fontFamily: "Pin Sans"
    fontWeight: 400
    rounded: 999px
  navigation:
    textColor: "{colors.muted}"
    height: 80px
    padding: "16px 16px 16px 16px"
    fontSize: 12px
    fontFamily: "Pin Sans"
    fontWeight: 400
    backgroundColor: "{colors.primary}"
  footer:
    textColor: "{colors.muted}"
    fontSize: 12px
    fontFamily: "Pin Sans"
    fontWeight: 400
    backgroundColor: "{colors.surface-alt}"
  link:
    textColor: "{colors.muted}"
    fontSize: 12px
    fontFamily: "Pin Sans"
    fontWeight: 400
  link-sm:
    textColor: "{colors.muted}"
    fontSize: 12px
    fontFamily: "Pin Sans"
    fontWeight: 400
    rounded: 8px
states:
  other-hover:
    target: other
    state: hover
    textDecoration: underline
breakpoints:
  - width: 375
    containerWidth: 359
    gridColumns: 4
    navLinksVisible: 6
    menuToggleVisible: false
    headingPx: 70
    bodyPx: 12
    sectionPaddingX: 0
  - width: 768
    containerWidth: 752
    gridColumns: 4
    navLinksVisible: 6
    menuToggleVisible: false
    headingPx: 70
    bodyPx: 12
    sectionPaddingX: 0
  - width: 1024
    containerWidth: 1008
    gridColumns: 4
    navLinksVisible: 6
    menuToggleVisible: false
    headingPx: 70
    bodyPx: 12
    sectionPaddingX: 0
  - width: 1280
    containerWidth: 1140
    gridColumns: 4
    navLinksVisible: 6
    menuToggleVisible: false
    headingPx: 70
    bodyPx: 12
    sectionPaddingX: 0
  - width: 1440
    containerWidth: 1140
    gridColumns: 4
    navLinksVisible: 6
    menuToggleVisible: false
    headingPx: 70
    bodyPx: 12
    sectionPaddingX: 0
coverage:
  statesFound: 61
  gradientsFound: 3
  rolesUnassigned: 3
  archetypesUnnamed: 0
  archetypesDetected: 0
  responsiveMeasured: true
  stylesheetsBlocked: true
  semanticRampDeclared: true
---

# Design System Inspired by Pinterest

## 1. Visual Theme & Atmosphere

Pinterest's design system embraces a clean, minimalist aesthetic with bold, confident use of the brand's signature red accent. The visual personality balances inspiring aspirational content with intuitive, uncluttered navigation. Rich typography hierarchy and generous whitespace create a welcoming, gallery-like experience that prioritizes user creativity and discovery. The system employs a predominantly white and neutral canvas with strategic color blocking through the red accent, creating focal points that draw attention to calls-to-action and key brand moments. The overall mood is sophisticated yet approachable, blending modern simplicity with warmth.

**Key Characteristics**
- Bold red accent (`{colors.accent}` — `#E60023`) used sparingly for maximum impact on CTAs and brand moments
- Clean white primary surfaces with subtle neutral grays for depth and hierarchy
- Sharp button corners (0px radius) paired with rounded input fields (`{rounded.xs}` — 12px), creating visual rhythm
- Generous spacing and minimal visual decoration supporting content-first design
- Single-tier shadow system (`rgba(0, 0, 0, 0.2) 0px 3px 12px 0px`) for subtle elevation without visual clutter
- Consistent pin-based interaction model with large, touch-friendly hit targets

## 2. Color Palette & Roles

### Primary
- **Brand Red** (`{colors.accent}` — `#E60023`): Primary call-to-action fills, hero buttons, brand identity markers, active states; establishes urgency and encourages user action

### Neutral Scale
- **Canvas** (`{colors.canvas}` — `#757570`): Default page background; provides soft, neutral container for content
- **Surface Alt / On Primary** (`{colors.surface-alt}` — `#000000`): Alternating section bands, body copy on light backgrounds, label text on brand-colored surfaces; primary text on white
- **Muted** (`{colors.muted}` — `#211922`): Secondary text, captions, reduced-prominence labels
- **Neutral 1** (`{colors.neutral-1}` — `#62625B`): Neutral accent for borders and subtle dividers
- **Neutral 2** (`{colors.neutral-2}` — `#E5E5E0`): Light neutral for secondary button fills and subtle backgrounds

### Accent / Decorative
- **Decorative Blue** (`{colors.accent-1}` — `#2B48D4`): Decorative accent with no assigned semantic role; used for visual interest on specific hero or feature sections

### Semantic / Status
- **Error** (`{colors.error}` — `#DD0E0E`): Error states and destructive action indicators

## 3. Typography Rules

### Font Family
**Pin Sans** (primary), fallback stack: `system-ui, -apple-system, sans-serif`

### Hierarchy

| Role | Font | Size | Weight | Line Height | Letter Spacing | Notes |
|---|---|---|---|---|---|---|
| Display XL | Pin Sans | 70px | 600 | Not measured | 0px | Hero headings, largest scale |
| Display LG | Pin Sans | 50px | 700 | Not measured | 0px | Major section headers |
| Display MD | Pin Sans | 48px | 900 | 1.1 | -0.5px | Bold hero announcements |
| Heading LG | Pin Sans | 38px | 700 | Not measured | 0px | Large section headers |
| Heading MD | Pin Sans | 36px | 900 | 1.1 | -0.5px | Bold mid-level headings |
| Heading SM | Pin Sans | 32px | 700 | 1.05 | -0.5px | Compact headings |
| Heading XS | Pin Sans | 28px | 700 | 1.1 | -0.5px | Small headings |
| Body XL | Pin Sans | 24px | 400 | 1.15 | 0px | Large body text |
| Body LG | Pin Sans | 20px | 400 | 1.4 | 0px | Standard large body copy |
| Body LG Strong | Pin Sans | 20px | 700 | 1.4 | 0px | Emphasized large body text |
| Body MD | Pin Sans | 16px | 400 | 1.4 | 0px | Default body text |
| Body SM | Pin Sans | 14px | 400 | Not measured | 0px | Reduced body text |
| Button MD | Pin Sans | 16px | 500 | 1.2 | 0px | Standard button text |
| Button MD Strong | Pin Sans | 16px | 700 | 1.4 | 0px | Bold button text |
| Caption XS | Pin Sans | 12px | 400 | 1.5 | 0px | Smallest text, helper captions |
| Caption XS Strong | Pin Sans | 12px | 500 | 1.3 | 0px | Emphasized captions |

### Principles
- **Negative letter-spacing on display sizes** (`-0.5px` on sizes 28px and above) creates confident, compressed headlines typical of brand identity
- **Weight progression** from 400 (body) through 500/600 (medium emphasis) to 700–900 (headings) provides clear visual hierarchy
- **Line height increases with size** in display scales (1.1–1.15) to maintain readability and prevent crowding at large sizes
- **Consistent body line height** of 1.4 ensures comfortable reading across medium and large body text
- **Button text uses medium weight** (500–700) to signal actionability without excessive boldness

## 4. Component Stylings

### Buttons

**Primary Filled** (Brand Red)
- Background: `{colors.accent}` (`#E60023`)
- Text color: `{colors.surface-alt}` (`#000000`)
- Font: `{typography.caption-xs}` (12px, weight 400)
- Padding: `8px 16px 8px 16px`
- Border radius: `{rounded.none}` (0px; sharp corners)
- Border: `0px solid transparent`
- Box shadow: `none`
- Min height: 48px
- **Usage**: Primary call-to-action buttons ("Join Pinterest for free", "Log in", "Sign up")

**Secondary Filled** (Neutral Light)
- Background: `{colors.neutral-2}` (`#E5E5E0`)
- Text color: `{colors.surface-alt}` (`#000000`)
- Font: `{typography.caption-xs}` (12px, weight 400)
- Padding: `8px 16px 8px 16px`
- Border radius: `{rounded.none}` (0px)
- Border: `0px solid transparent`
- Box shadow: `none`
- Min height: 48px
- **Usage**: Secondary actions ("I already have an account")

**Outline** (White with Border)
- Background: `#FFFFFF`
- Text color: `{colors.surface-alt}` (`#000000`)
- Font: `{typography.caption-xs}` (12px, weight 400)
- Padding: `12px 44px 12px 16px`
- Border radius: `{rounded.none}` (0px)
- Border: `1px solid #919190`
- Box shadow: `none`
- Min height: 48px
- **Usage**: Tertiary actions with visible containment

**Text / Ghost** (No Background)
- Background: `#FFFFFF`
- Text color: `{colors.surface-alt}` (`#000000`)
- Font: `{typography.caption-xs}` (12px, weight 400)
- Padding: `8px 16px 8px 16px`
- Border radius: `{rounded.none}` (0px)
- Border: `0px solid transparent`
- Box shadow: `none`
- Min height: 48px
- **Usage**: Minimal text-only actions

**Icon** (No Background, No Padding)
- Background: `transparent`
- Text color: `{colors.surface-alt}` (`#000000`)
- Font: `{typography.caption-xs}` (12px, weight 400)
- Padding: `0px 0px 0px 0px`
- Border radius: `{rounded.none}` (0px)
- Border: `0px none transparent`
- Box shadow: `none`
- Width: 48px; Height: 48px
- **Usage**: Icon-only controls (menu toggles, close buttons)

### Navigation

**Header Navigation**
- Background: `#FFFFFF`
- Text color: `{colors.muted}` (`#211922`)
- Font: `{typography.caption-xs}` (12px, weight 400)
- Padding: `{spacing.md}` (`16px 16px 16px 16px`)
- Border radius: `{rounded.none}` (0px)
- Border: `0px none transparent`
- Box shadow: `none`
- Height: 80px
- Full width: 1440px
- **Layout**: Horizontal flex layout; logo on left, search center, nav links + auth buttons on right
- **Responsive**: Nav links remain visible across all measured breakpoints (375px–1440px); no hamburger menu toggle observed

### Footer

**Main Footer**
- Background: `{colors.surface-alt}` (`#000000`)
- Text color: `{colors.muted}` (`#211922`)
- Font: `{typography.caption-xs}` (12px, weight 400)
- Padding: `0px 0px 0px 0px`
- Border radius: `{rounded.none}` (0px)
- Border: `0px none transparent`
- Box shadow: `none`
- Height: 403.562px
- Full width: 1440px
- **Usage**: Dark band at page bottom; contains secondary navigation, legal links, social icons

### Cards & Containers

**Link Card (Large)**
- Background: `transparent`
- Border radius: `{rounded.none}` (0px)
- Box shadow: `none`
- Dimensions: 1140px wide, 600px tall
- **Usage**: Pin/tile containers in masonry grid; transparent to allow background images to show

**Link Card (Small)**
- Background: `transparent`
- Border radius: `{rounded.xs}` (`12px`; mild rounding on pin thumbnails)
- Box shadow: `{colors.error}` lifted shadow — `rgba(0, 0, 0, 0.2) 0px 3px 12px 0px`
- Dimensions: 273px wide, 275.781px tall
- **Usage**: Pin cards in search results and feed grids

**Badge** (Pill-Shaped)
- Background: `transparent`
- Text color: `{colors.muted}` (`#211922`)
- Font: `{typography.caption-xs}` (12px, weight 400)
- Border radius: `{rounded.full}` (9999px; full pill shape)
- Box shadow: `rgba(0, 0, 0, 0.2) 0px 3px 12px 0px`
- **Usage**: Categorization labels, topic tags

### Inputs & Forms

**Text Input / Search Field**
- Background: `#FFFFFF`
- Text color: `{colors.surface-alt}` (`#000000`)
- Font: `{typography.body-md}` (16px, weight 400)
- Border radius: `{rounded.xs}` (`12px`)
- Border: `{spacing.xxs}` (`1px`) solid `#919190` (neutral gray)
- Padding: standard form spacing (inferred 12–16px internal)
- **Placeholder color**: Muted gray
- **Usage**: Search bar ("Search for easy dinners, fashion, etc."), email/password fields in modals

### Modal Dialog

**Cookie Consent Modal**
- Background: `#FFFFFF`
- Border radius: `{rounded.sm}` (`16px`)
- Box shadow: `rgba(0, 0, 0, 0.2) 0px 3px 12px 0px`
- Max width: ~520px (observed in screenshots)
- Text color: `{colors.surface-alt}` (`#000000`)
- Font: `{typography.body-md}` (16px, weight 400) for body text
- Heading: `{typography.heading-sm}` (32px, weight 700) or similar
- **Button arrangement**: Three buttons across bottom ("Reject all", "Let me choose", "Accept all")
  - "Reject all": Secondary Filled (`{colors.neutral-2}`)
  - "Let me choose": Secondary Filled
  - "Accept all": Primary Filled (`{colors.accent}`)

## 5. Layout Principles

### Spacing System

**Base unit**: `{spacing.xs}` = 8px

**Scale** (cumulative multiples of 4px):
- `{spacing.xxs}` = 4px (micro spacing, borders)
- `{spacing.xs}` = 8px (tight internal spacing)
- `{spacing.sm}` = 12px (compact padding)
- `{spacing.md}` = 16px (default padding, navigation)
- `{spacing.lg}` = 20px (generous padding)
- `{spacing.xl}` = 24px (card/section margins)
- `{spacing.xxl}` = 32px (larger gaps between sections)
- `{spacing.xxxl}` = 36px (substantial spacing)
- `{spacing.section}` = 40px (section-level padding)
- `{spacing.band}` = 64px (full-bleed band spacing)

**Usage context**:
- Buttons and form controls: `{spacing.md}` to `{spacing.lg}` internal padding
- Section padding: `{spacing.section}` to `{spacing.band}` (40px–64px)
- Card margins: `{spacing.xl}` to `{spacing.xxl}` (24px–32px)
- Text margins: `{spacing.md}` to `{spacing.lg}` (16px–20px)

### Grid & Container

- **Max container width**: 1140px (observed at 1280px+ breakpoints)
- **Full bleed sections**: 1440px (gutters absorbed at viewport limits)
- **Column count**: Measured as 4-column grid across all breakpoints (375px–1440px), suggesting flexible masonry layout for pins rather than rigid column lock
- **Content padding**: Measured as 0px section padding-x on mobile (375px viewport); content fills edge-to-edge

### Whitespace Philosophy

The design prioritizes generous breathing room around content. Large display typography sits atop ample whitespace to create hierarchy and focus. Hero sections employ full-bleed backgrounds with 40–64px vertical padding. Pin cards maintain explicit gaps (tile spacing in masonry) rather than dense packing. Navigation and modals use consistent `{spacing.md}` (16px) internal padding. This creates a gallery-like, uncluttered aesthetic that lets user-generated content (pins, images) shine.

### Border Radius Scale

- `{rounded.none}` = 0px: Buttons (primary, secondary, outline, text, icon), navigation, footer, large link cards
- `{rounded.xs}` = 12px: Input fields, small badges, search bar
- `{rounded.sm}` = 16px: Cards, modals, decorative rounded containers
- `{rounded.full}` = 9999px: Pill-shaped badges, circular profile avatars, topic tags

### Border Widths

- **Thin** (`1px`): Input field borders (search, form controls)

## 6. Depth & Elevation

| Level | Treatment | Use |
|---|---|---|
| Flat | No shadow, solid background | Buttons (all variants), primary surfaces, navigation, footer |
| Lifted | `rgba(0, 0, 0, 0.2) 0px 3px 12px 0px` | Small link cards (pin thumbnails), badges, modals |

**Shadow Philosophy**

Pinterest employs a **single-tier shadow system** optimized for subtle lift and visual clarity. Only one shadow value is in use: `rgba(0, 0, 0, 0.2) 0px 3px 12px 0px`. This shadow is reserved for components that require visual separation from the background (small pin cards, topic badges, modals). Most interactive elements (buttons, navigation) remain flat, relying on color and typography for prominence rather than depth. This minimalist approach keeps the interface clean and prioritizes content over chrome.

### Opacity Levels

No opacity scale data was extracted. The only observed opacity values are within the shadow definition (`rgba(0, 0, 0, 0.2)`), which is decorative rather than semantic. Disabled and hover states were not measured in extracted stylesheets.

### Z-index / Layering

| Layer | Z-index | Use |
|---|---|---|
| Base | 1–5 | Default content and components |
| Sticky | 100, 671 | Persistent navigation, sticky headers |
| Modal | 1000 | Overlay dialogs (cookie consent, modals), highest stacking |

## 7. Do's and Don'ts

### Do
- **Use the red accent sparingly** — reserve `{colors.accent}` (`#E60023`) for primary CTAs, brand moments, and high-priority actions to maintain visual impact
- **Pair sharp buttons with rounded inputs** — maintain the sharp (`0px`) button radius while using `{rounded.xs}` (12px) for text fields to create visual rhythm
- **Maintain 4-column masonry layout** for pin grids across all breakpoints; allow flexible card sizing within columns
- **Apply the single shadow** (`rgba(0, 0, 0, 0.2) 0px 3px 12px 0px`) to floating components (cards, badges, modals) for subtle elevation
- **Use `{typography.heading-md}` (36px, weight 900, -0.5px letter-spacing)** for bold hero announcements and primary page headings
- **Follow the spacing scale** religiously — use `{spacing.md}` (16px) as default padding; scale up to `{spacing.section}` (40px) for sections and `{spacing.band}` (64px) for full-bleed bands
- **Place all navigation links in top header** at desktop scale; ensure search and auth controls remain horizontal in the 80px header bar
- **Use pill-shaped badges** (`{rounded.full}`) for category tags and topic indicators; apply the shadow for subtle containment

### Don't
- **Don't overload components with shadow** — the system uses exactly one shadow depth; do not layer or amplify it for emphasis
- **Don't round button corners** — primary, secondary, outline, text, and icon buttons all use `0px` radius; maintain the sharp, utilitarian aesthetic
- **Don't invent new colors** — the palette is tightly defined (white, red, blacks, grays); do not add intermediate colors without brand approval
- **Don't mix font weights arbitrarily** — heading weights are 700–900; body is 400; buttons are 500–700; stick to the hierarchy
- **Don't apply the shadow to buttons** — buttons remain flat with no shadow; shadow is reserved for cards and modals only
- **Don't exceed the max container width of 1140px** — full-bleed sections can be 1440px, but content should wrap to 1140px on large screens
- **Don't add hover/active states without brand assets** — interaction states were not comprehensively measured; stick to color-only emphasis (underline for links, opacity fade for disabled)
- **Don't use the decorative blue** (`{colors.accent-1}` — `#2B48D4`) for semantic roles — it has no assigned semantic purpose and should remain decorative

## 8. Responsive Behavior

### Breakpoints

| Viewport | Content Width | Grid Columns | Key Changes | Notes |
|---|---|---|---|---|
| 375px | 359px | 4 | Hero text: 70px; body: 12px; section padding: 0px | Mobile: full-bleed edge-to-edge layout |
| 768px | 752px | 4 | No change from 375px | Tablet: same content sizing as mobile |
| 1024px | 1008px | 4 | No change from 375px | iPad: same content sizing as mobile |
| 1280px | 1140px | 4 | Content width caps at 1140px | Desktop: container max-width enforced; full-bleed sections remain 1440px |
| 1440px | 1140px | 4 | No change from 1280px | Large desktop: same as 1280px; no further expansion |

### Touch Targets

- **Minimum height**: 48px for all interactive elements (buttons, inputs, link cards)
- **Minimum width**: 48px for icon buttons
- **Spacing between targets**: `{spacing.md}` (16px) minimum horizontal gap; `{spacing.lg}` (20px) or more vertical spacing in stacked lists
- **Pin cards**: 273px wide × 275.781px tall on mobile/tablet; masonry layout adapts column count based on available space (not explicitly measured, inferred from 4-column grid)

### Collapsing Strategy

- **Navigation**: Links remain visible across all measured breakpoints (375px–1440px); no hamburger menu toggle was observed in extraction
- **Hero section**: Display size remains constant at 70px across all breakpoints; no responsive scaling of main heading
- **Body text**: Caption size remains 12px across all breakpoints; body text does not reflow to smaller sizes
- **Container width**: Content width increases linearly from 359px (375px viewport) to 1140px (1280px+), suggesting proportional scaling with available space rather than discrete breakpoint jumps
- **Section padding**: 0px horizontal padding maintained on all breakpoints; full-bleed edge-to-edge layout across mobile, tablet, and desktop

## 9. Agent Prompt Guide

### Quick Color Reference
- **Primary CTA & Brand Accent**: Red (`{colors.accent}` — `#E60023`)
- **Background / Canvas**: Gray (`{colors.canvas}` — `#757570`)
- **Heading & Primary Text**: Black (`{colors.surface-alt}` — `#000000`)
- **Secondary Text & Captions**: Dark Brown (`{colors.muted}` — `#211922`)
- **Secondary Button Fill**: Light Gray (`{colors.neutral-2}` — `#E5E5E0`)
- **Error**: Red (`{colors.error}` — `#DD0E0E`)
- **Decorative Accent** (no semantic role): Blue (`{colors.accent-1}` — `#2B48D4`)

### Iteration Guide

1. **Button styling**: All buttons use sharp corners (`0px` radius), flat fill (no shadow), and 48px minimum height; primary buttons are red (`#E60023`), secondary are light gray (`#E5E5E0`), outline has 1px border
2. **Typography hierarchy**: Use `{typography.display-md}` (48px, weight 900, -0.5px letter-spacing) for bold announcements, `{typography.heading-md}` (36px, weight 900) for section headings, `{typography.body-md}` (16px, weight 400) for standard copy
3. **Shadow**: Apply `rgba(0, 0, 0, 0.2) 0px 3px 12px 0px` to floating components (small pin cards, badges, modals) only; buttons and navigation remain flat
4. **Spacing**: Use multiples of 4px (`{spacing.xs}` = 8px base); default padding is `{spacing.md}` (16px); section-level padding is `{spacing.section}` (40px) to `{spacing.band}` (64px)
5. **Border radius**: Buttons are sharp (`0px`), inputs are `{rounded.xs}` (12px), modals/cards are `{rounded.sm}` (16px), badges are `{rounded.full}` (9999px pill)
6. **Container width**: Cap content at 1140px on 1280px+ viewports; allow full-bleed sections at 1440px
7. **Navigation**: 80px fixed header with horizontal layout; logo left, search center, nav links + auth right; remains visible at all breakpoints
8. **Responsive strategy**: Proportional scaling from 359px (mobile) to 1140px (desktop); 4-column masonry grid maintained across all breakpoints; no hamburger menu

## 10. Known Gaps

- **Interaction states**: Comprehensive hover, active, focus, and disabled state styling was not extracted from the site's stylesheets. The extraction includes references to CSS variables for hover/focus backgrounds and text colors, but the actual computed values are unavailable; implement semantic focus rings (e.g., `outline: 2px solid #E60023`) and standard underlines on link hover based on common patterns.
- **Dark mode / theme variants**: No dark-mode theme was observed or extracted; the extracted colors represent the light mode only. The system may have a dark variant, but it was not measured.
- **Opacity / transparency states**: No explicit opacity scale for disabled, loading, or reduced states was extracted. The only opacity value found is within the shadow definition (20% opacity on black). Disabled state treatment is not documented.
- **Decorative colors without roles**: Three colors (`{colors.accent-1}` — `#2B48D4`, `{colors.neutral-1}` — `#62625B`, `{colors.neutral-2}` — `#E5E5E0`) lack clear semantic roles in the extracted data; treat them as decorative or use-case-specific rather than foundational to the system.
- **Extended component library**: Only buttons, navigation, footer, link cards, badges, inputs, and modals were extracted and documented. Other components (tabs, dropdowns, tooltips, pagination, breadcrumbs, alerts, carousels) may exist but were not measured.
- **Animation & transition timing**: No motion or transition values were extracted; the system likely includes CSS animations for interactions, but specific durations and easing functions are not available.
- **Accessibility features**: Focus outlines, ARIA attributes, and keyboard navigation patterns were not explicitly measured or documented.
- **Surfaces behind authentication**: The Pinterest profile, settings, and account management interfaces were not visited, so components and styling on authenticated pages are outside the scope of this extraction.
- **Responsive breakpoint media queries**: Only measured viewport widths and resulting content/grid changes are documented; CSS `@media` query thresholds may differ from the visual breakpoints observed.