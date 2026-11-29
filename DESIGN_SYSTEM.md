# Design system and interaction rules

**Status:** implemented in the local build. The owner asked for a polished
redesign on 26 November 2026 and supplied `style-DESIGN.md` (a Pinterest-derived
extraction) as the direction; the tokens below are that system adapted to a
private editorial library. It still awaits formal sign-off.

## 1. Principles

- **Images first.** Spreads are the interface. Chrome is a warm neutral canvas,
  one red accent, and generous whitespace; nothing decorative competes with the
  magazines.
- **One accent.** Red is reserved for the primary action and the brand mark.
  Everything else is white, warm neutrals and ink.
- **One shape language.** Pills for every control (buttons, inputs, chips,
  badges); 16px rounded surfaces for cards and panels. Spreads stay square — a
  radius clipped the corners of the magazine page, so page images are never
  rounded. One soft shadow, used only to lift floating or hovered content.
- **Editorial typography without webfonts.** A single system sans, tight
  letter-spacing on display sizes, weight 650–700 for headings, 400 for body.
- **Everything is private.** No social affordances, sharing or public links. The
  local phase runs without sign-in; the footer says "Local library · sign-in
  disabled" so an open instance is never mistaken for a protected one.

## 2. Tokens

All tokens are CSS custom properties on `:root`, overridden by
`[data-theme="dark"]` in `app/static/css/app.css`.

| Group | Tokens |
|---|---|
| Surfaces | `--bg` `#fef8f9`, `--surface` `#ffffff`, `--surface-2` `#f4eeef`, `--surface-3` `#ece7e8` |
| Text | `--text` `#1c1012`, `--muted` `#706769` |
| Lines | `--line` `#dad5d6`, `--line-strong` `#918f8f` |
| Action | `--accent` `#e60023`, `--accent-contrast` `#ffffff`, `--accent-soft`, `--danger` |
| Footer | `--footer-bg` `#1c1012`, `--footer-text` `#b9b0b1` |
| Shape | `--radius-sm` 10px, `--radius` 16px, `--radius-lg` 22px, `--pill` 999px |
| Depth | `--shadow` (single lift), `--shadow-soft` (cards, search field) |
| Space | `--space-1` … `--space-5` (0.4 → 3rem) |
| Type | `--font-sans` / `--font-display` (system UI stack), `--font-mono` |
| Layout | `--gutter` (6.25rem side padding; 2rem ≤80rem, 1rem ≤42rem), `--card-size` (gallery card width, 100–1500px), `--ui-scale` (interface size, 1–2.5) |

Dark theme keeps the same token names: black surfaces on a near-black canvas,
`--accent` becomes `#ffc7d0` with ink text, the footer stays black. The supplied
palette's dark canvas (`#757570`) was darkened to `#161314` because white body
text on it measured below comfortable contrast.

## 3. Typography

| Role | Face | Size |
|---|---|---|
| Page title (`h1`) | sans, 700 | `clamp(2rem, 1.4rem + 2.2vw, 2.9rem)`, `-0.02em` |
| Section (`h2`) | sans, 700 | 1.4rem |
| Story title inside Details | sans, 700 | `clamp(1.55rem, 1.2rem + 1.4vw, 2.1rem)` |
| Body | sans, 400 | 16px / 1.45 |
| Meta, captions | sans, 400 | 0.78–0.95rem, `--muted` |
| Eyebrow / keyword label | sans, 700 | 0.7rem, uppercase, `0.11–0.14em` tracking |

## 4. Components

| Component | Rules |
|---|---|
| Header | Sticky, 5rem, blurred white, red brand mark, Explore/My Library pills with a filled current state, interface-size control (− 100% +) and theme toggle. Wraps onto extra rows when the interface size stops the three groups fitting one line. Brand text hides below 42rem. |
| Button | Pill, 1.02rem/**700**, min-height 3.4rem, 0.85/1.8rem padding. Solid red (primary), quiet (white with a strong border), danger (outline, danger text). `button-small` 2.6rem, 0.85rem/700 for image-level actions. |
| Field | Label above control; pill inputs 1.05rem, 3.4rem tall; focus swaps to a 3px `--accent-soft` ring. |
| Search bar | Four columns ≥60rem (query, magazine, issue, Search); two columns to 42rem; stacked below. Query field is white with the soft shadow. |
| Card | First spread only, no title/magazine/issue caption. Spread-count badge and Save appear in a bottom gradient on hover/focus, always visible on touch. 16px radius, one shadow on hover. |
| Gallery | CSS columns driven by one `--card-size` width: 100–1500px from the size slider, default 275px. The column count is never capped, so a small size packs many cards per row and a large size drops to one. Gap scales with the card (`clamp(6px, 7% of size, 24px)`). Cards never crop the image. |
| Collection card | 2×2 cover mosaic (1–4 images), name, item count, parent path. Empty collections show a placeholder. |
| Saved item | Image, title, whole-story/single-spread label, actions (up, down, move/copy, remove). Missing sources become a dashed placeholder with Remove only. |
| Dialog | Native `<dialog>`, 22px radius, backdrop blur, close button, actions bottom-right. |
| Viewer | Full-screen dark dialog: caption bar, zoom out/in, close, previous/next, Escape to close, arrows to navigate, `+`/`-` to zoom (1×–4×). |
| Toast | Bottom centre, pill, inverted colours, auto-dismiss after 4.5 s. |
| Empty state | Dashed container, heading, one sentence, primary action. |
| Footer | Full-bleed dark band, 0.75rem muted text, mode label and version. |

## 5. Story page order

The story page leads with the work, not with metadata:

1. Breadcrumb (Explore / magazine).
2. Every spread in reading order, each with a one-line caption (spread number,
   source pages, pixel size) and its own Save spread / Download actions.
3. **Save story** (primary) and **Download all spreads (ZIP)** (quiet). These are
   never hidden.
4. **Details** disclosure — closed by default; contains the title, magazine/issue/
   section line, summary and byline. The summary row shows magazine · issue.
5. **Tags** disclosure — closed by default; keyword chips grouped by category,
   each a link into a new search.
6. **Similar layouts** gallery.

The spreads themselves have square corners and fill the column at 100% width.
Details and Tags are native `<details>`/`<summary>` panels (16px radius, hairline
divider, chevron), so they open without JavaScript and stay keyboard accessible.

## 6. Layout and responsive rules

- The page is full width: `--gutter` gives 100px side padding on wide screens
  (2rem ≤80rem, 1rem ≤42rem). Header, main and footer share the same gutter, so
  navigation, content and footer text line up on one axis.
- At `≤60rem` the search bar becomes two columns; at `≤42rem` it stacks, the
  gallery still follows the size slider (cards nest at its width), the slider
  shortens to 6.5rem, card overlays stay visible, collection covers reduce to two columns, viewer arrows are hidden in
  favour of swipe/keyboard, the panel hint is dropped and the chevron takes its
  place at the right edge.
- **Interface size:** the header's − / + control raises `--ui-scale` from 1 to 2.5 in
  0.25 steps (100%–250%). The root font size is `calc(16px * --ui-scale)`, and
  every size is expressed in rem — type, paddings, control heights, radii, tag
  chips and the gallery card width — so the whole interface grows in proportion
  without switching layout mode. `--gutter`, the card-size default, the card gap
  and the small-card container threshold were converted from px to rem for this.
  Media queries keep resolving against the viewport, so large sizes reflow the
  search bar through container queries on `main`, not breakpoints. The value is
  stored in `localStorage` (`edl-ui-scale`) and applied by an inline head script
  before first paint.
- Gallery card size is a user preference stored in `localStorage`
  (`edl-card-size`), set by the toolbar slider or its − / + buttons in 100px
  steps and shown as pixels next to the slider.

## 7. Interaction rules

- **Search:** debounced 300 ms, also submitted explicitly with the form. Comma
  groups and quoted phrases are concepts; known multi-word keywords such as
  `black and white` stay together; synonyms (`monochrome`) match exactly.
- **URL state:** `q`, `magazine`, `issue` and `seed` are kept in the URL with
  `replaceState`, so a reload or shared local URL restores the same view.
- **Shuffle:** generates a new seed and re-ranks without a query.
- **Pagination:** 40 cards per request, appended by an IntersectionObserver with
  a 700 px root margin. Ranking is deterministic for a given library state, seed
  and query; new content appears on the next search or refresh.
- **Back navigation:** the browser's own history restores the URL state; beyond
  the first page, items are re-fetched rather than restored from memory.
- **Saving:** every Save button opens the shared dialog, which reads existing
  destinations, supports toggling membership and creating a collection inline.
  Saving is idempotent; removal needs the saved item id, supplied by the API.
- **Destructive actions:** deleting a collection asks for confirmation and names
  the scope; removing a saved item asks for confirmation; the source library is
  never deleted from the browser.
- **Feedback:** loading text in the gallery status line, error text for a failed
  request, toasts for completed mutations.

## 8. Accessibility

- Skip link to `#main`; one `main` landmark; `aria-current` on navigation.
- Visible `:focus-visible` outline (2px accent, offset 3px) on every control.
- All images have descriptive alt text ("First spread of …", "… — spread N");
  decorative collection cover images use empty alt text.
- Dialogs use native `<dialog>` with `showModal`, so focus is trapped and Escape
  closes them; the viewer also handles arrow keys and zoom keys.
- Disclosures are native `<details>`/`<summary>`; the keyword group headings stay
  real `h2`s inside the Tags panel.
- Buttons carry `aria-label`s where the visible glyph is symbolic (theme, up,
  down, close).
- Colour is never the only signal: missing items are both labelled and styled.
- `prefers-reduced-motion` disables transitions.

## 9. States

| State | Presentation |
|---|---|
| Empty library | "The library is empty" with the push command |
| Empty scope (filters) | "No stories in this scope" with a clear action |
| No keyword matches | Notice above the gallery, then the full library in ranked order |
| No similar layouts | "No close matches yet" instead of an empty gallery |
| Loading more | Status line text |
| Failed request | Error text in the status line or an error toast |
| Missing saved item | Dashed placeholder, "No longer available", Remove only |
| Saved but no image | Card placeholder ("No image available") |
| Details / Tags | Closed by default, opened with a click, announced by the disclosure |

## 10. Verification and limits

- Reviewed in the local preview at 127.0.0.1:8765 (registered preview at 540 px
  wide, plus light and dark themes): story order, spread captions, actions,
  Details and Tags open states, gallery overlays, footer.
- Desktop layout checked by measurement at a 1280 px viewport: 1140 px content
  column, four-column search bar, three gallery columns, no horizontal overflow.
  A desktop screenshot could not be captured (the panel captured at its docked
  width).
- Not verified: systematic screen-size checks at 390/768/1440 px, a screen reader
  pass, contrast measurements, and touch gestures on real mobile hardware.
- Masonry uses CSS columns, so reading order runs down each column rather than
  strictly left-to-right; acceptable for inspiration browsing, not for a
  chronological feed.
- The viewer zoom scales the image inside a scrollable stage; it does not add
  pan-on-drag gestures.
