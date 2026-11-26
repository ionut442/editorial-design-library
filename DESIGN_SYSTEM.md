# Design system and interaction rules

**Status:** implemented in the local build (M2/M3). The owner has not formally
approved the visuals; the system below is the implemented baseline, recorded so
later changes are deliberate.

## 1. Principles

- **Images first.** Chrome is quiet: warm neutral surfaces, thin rules, no
  decorative panels or gradients behind content. The spreads carry the colour.
- **Editorial typography.** A serif display face for titles and collection names;
  the system sans for interface text. No web fonts are fetched.
- **One shape language.** Pills for controls, rounded rectangles for surfaces;
  a single border colour and a single shadow token.
- **Everything is private.** No social affordances, sharing, counts of viewers or
  public links. The local phase runs without sign-in at the owner's request; the
  footer says "Local library · sign-in disabled" so an open instance is never
  mistaken for a protected one.

## 2. Tokens

All tokens are CSS custom properties on `:root`, overridden by
`[data-theme="dark"]` in `app/static/css/app.css`.

| Group | Tokens |
|---|---|
| Surfaces | `--bg`, `--surface`, `--surface-2` |
| Text | `--text`, `--muted` |
| Lines | `--line`, `--line-strong` |
| Actions | `--accent`, `--accent-contrast`, `--danger`, `--danger-contrast` |
| Shape | `--radius-sm` 6px, `--radius` 12px, `--radius-lg` 18px |
| Depth | `--shadow` (one elevation) |
| Space | `--space-1` … `--space-5` (0.35 → 3rem) |
| Type | `--font-display`, `--font-sans`, `--font-mono` |
| Layout | `--measure` 74rem, `--card-min` (gallery density) |

Light: warm off-white `#f7f5f1`, near-black text `#16150f`. Dark: `#101011`
background, warm off-white text `#f2efe8`. Both directions keep the same token
names, so components never branch on theme.

## 3. Typography

| Role | Face | Size |
|---|---|---|
| Page title (`h1`) | display serif | `clamp(1.7rem, 1.2rem + 1.6vw, 2.4rem)` |
| Section (`h2`) | display serif | 1.15rem |
| Body | sans | 16px / 1.55 |
| Meta, captions | sans | 0.82–0.9rem, `--muted` |
| Keyword category label | sans | 0.72rem, uppercase, letter-spaced |

## 4. Components

| Component | Rules |
|---|---|
| Header | Sticky, blurred background, brand + Explore/My Library + theme toggle + sign out. Brand text hides below 42rem. |
| Button | Pill, 0.9rem, three variants: solid (`--accent`), quiet (outline), danger (outline, danger text). `button-small` for card and row actions. |
| Field | Label above control, pill inputs, full-width in dialogs. |
| Card | First spread only, no title/magazine/issue caption. Spread count and Save appear over the image on hover/focus; always visible on touch. Placeholder for a story without an image. |
| Gallery | CSS columns, `--card-min` 17rem by default; density compact 12rem, large 24rem. Cards never crop the image. |
| Keywords | Chips grouped by category; each chip is a link that starts a new search. |
| Spread | Full-width image, `zoom-in` cursor, caption with spread number, source pages and dimensions, plus Save spread and Download. |
| Collection card | 2×2 cover mosaic (1–4 images), name, item count, parent path. Empty collections show a placeholder. |
| Saved item | Image, title, whole-story/single-spread label, actions (up, down, move/copy, remove). Missing sources become a dashed placeholder with Remove only. |
| Dialog | Native `<dialog>`, centred surface, backdrop blur, close button, actions bottom-right. |
| Viewer | Full-screen dark dialog: caption bar, zoom out/in, close, previous/next, Escape to close, arrows to navigate, `+`/`-` to zoom (1×–4×). |
| Toast | Bottom centre, one line, auto-dismiss after 4.5 s; error variant uses danger colours. |
| Empty state | Dashed container with a heading, one sentence and a primary action. |

## 5. Layout and responsive rules

- Content width is capped at 74rem, with fluid side padding.
- At `≤60rem` the search bar becomes two columns; at `≤42rem` it stacks, the
  gallery becomes one column (two when density is compact), card overlays stay
  visible, collection covers reduce to two columns and viewer arrows are hidden
  in favour of swipe/keyboard.
- Gallery density is a user preference stored in `localStorage` (`edl-density`).

## 6. Interaction rules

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

## 7. Accessibility

- Skip link to `#main`; one `main` landmark; `aria-current` on navigation.
- Visible `:focus-visible` outline (2px, offset 3px) on every control.
- All images have descriptive alt text ("First spread of …", "… — spread N");
  decorative collection cover images use empty alt text.
- Dialogs use native `<dialog>` with `showModal`, so focus is trapped and Escape
  closes them; the viewer also handles arrow keys and zoom keys.
- Buttons carry `aria-label`s where the visible glyph is symbolic (theme, up,
  down, close).
- Colour is never the only signal: missing items are both labelled and styled.
- `prefers-reduced-motion` disables transitions.

## 8. States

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

## 9. Verification and limits

- Rendered and exercised in the local browser at 127.0.0.1:8765: Explore with the
  full 93-story library, live search, save dialog write, story details,
  full-screen viewer, My Library. No console errors and every asset returned 200.
- Not verified: systematic screen-size checks at 390/768/1440 px, a screen reader
  pass, contrast measurements, and touch gestures on real mobile hardware.
- Masonry uses CSS columns, so reading order runs down each column rather than
  strictly left-to-right; acceptable for inspiration browsing, not for a
  chronological feed.
- The viewer zoom scales the image inside a scrollable stage; it does not add
  pan-on-drag gestures.
