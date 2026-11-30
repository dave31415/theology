# Theo logos

The original artwork, each 1254 × 1254 and full-bleed (no margin):

- `Theo-Burgundy.png`: cream on burgundy, used with the light theme.
- `New-Dark-Logo.png`: terracotta and soft cream on charcoal (`#28292c`, on a darker margin that
  is cropped off), used with the dark theme.
- `Theo-Orange.png`: terracotta and cream on near-black. The earlier dark logo; still the source
  of the sidebar's book mark.

The web app's copies in `web/public/` are generated from these:

- `logo-light.png` (Burgundy) and `logo-dark.png` (New-Dark-Logo, cropped to its square): 512 px
  with transparent rounded corners, for the welcome screen.
- `favicon-32.png`, `favicon-64.png`: the Burgundy book on its own, since the wordmark can't be
  read at tab size.
- `apple-touch-icon.png` (180), `icon-192.png`, `icon-512.png`: home-screen and manifest icons
  (Burgundy, full-bleed; the OS rounds them).
- `book-mark.png`: the book's strokes as an alpha mask. The sidebar tints it with the theme
  accent colour.

Colours in the artwork: burgundy `#610f16`, cream `#fcf4e4`, terracotta `#f08868`, near-black
`#0d0a10`.
