# Theo logos

The original artwork, each 1254 × 1254:

- `Latest-Light.png`: cream on burgundy, with a bolder tagline, on a white margin. The light theme's
  welcome logo.
- `Latest-Dark.png`: terracotta and soft cream on charcoal (`#27292d`), with a bolder tagline, on a
  darker margin. The dark theme's welcome logo.

Earlier versions, full-bleed or kept for the small icons:

- `Theo-Burgundy.png`: cream on burgundy, full-bleed. The source of the small icons (favicons,
  home-screen and manifest icons).
- `New-Dark-Logo.png`: the first charcoal version (superseded by Latest-Dark).
- `Theo-Orange.png`: terracotta and cream on near-black. The earlier dark logo; still the source
  of the sidebar's book mark.

The web app's copies in `web/public/` are generated from these:

- `logo-light.png` (Latest-Light) and `logo-dark.png` (Latest-Dark): each cropped to its rounded
  square, 512 px with transparent rounded corners, for the welcome screen.
- `favicon-32.png`, `favicon-64.png`: the Burgundy book on its own, since the wordmark can't be
  read at tab size.
- `apple-touch-icon.png` (180), `icon-192.png`, `icon-512.png`: home-screen and manifest icons
  (Burgundy, full-bleed; the OS rounds them).
- `book-mark.png`: the book's strokes as an alpha mask. The sidebar tints it with the theme
  accent colour.

Colours in the artwork: burgundy `#610f16`, cream `#fcf4e4`, terracotta `#f08868`, near-black
`#0d0a10`.
