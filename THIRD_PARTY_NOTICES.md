# Third-party and asset notices

The root Apache-2.0 license covers AgentWrapped's project code and documentation in this proposal. It does not replace third-party licenses or grant general rights to ES branding, music or trademarks. The proposed limited ES asset permission is in [BRANDING.md](BRANDING.md) and [licenses/ES-BRAND-ASSETS.md](licenses/ES-BRAND-ASSETS.md); it is a review draft, not an operative grant.

## Fonts

The bundled font families are Anybody, Big Shoulders Display, Dela Gothic One, Fraunces, Geist, Geist Mono, Instrument Serif and Unbounded. Their upstream SIL Open Font License notices are retained individually in [licenses/fonts](licenses/fonts), with source URLs and upstream blob IDs in `sources.json`. The original supplied notice also remains in `assets/fonts/OFL-LICENSE.txt`.

Retain those notices when redistributing fonts. Font licenses and reserved font names remain independent of the project's software license. Before a public release, compare the bundled font files with their upstream family/version attribution.

## Reference theme and music

| Files | Status in this private repository |
|---|---|
| `assets/logos/` | ES Consulting logos. Excluded from Apache-2.0. Proposed Wrapped-only permission requires owner/legal review and asset approval. |
| `assets/crew/` | Supplied ES reference illustrations. Excluded from Apache-2.0. Proposed Wrapped-only permission requires owner/legal review and asset approval. |
| `assets/partners/` | Partner badges and marks supplied with the reference theme. Their presence is not a grant of trademark or redistribution rights. |
| `assets/music/es-wrapped-music.mp3` | Supplied soundtrack. No redistribution license was included in the source bundle; clear it or replace/remove it before public release. |

Keeping these assets in a private working repository does not establish a public redistribution grant. A public release must document approved terms or replace the affected assets. `--no-music` and `--no-partners` omit those elements from rendered output; they do not remove files from a repository or release archive.

The ES proposal applies only to approved logo/crew versions in `assets/brand-manifest.json`. It deliberately does not extend to partner badges or the soundtrack. Earlier MIT terms for code did not cover these reserved assets; the historical code notice remains in `licenses/LEGACY-MIT.txt`.

## Rendering tools

Playwright and Chromium are installed separately. FFmpeg is an external executable whose applicable license depends on its build. No Playwright, Chromium or FFmpeg binary is vendored here. Follow their own terms when distributing an installer or binary bundle.

## Agent launcher icons

The Claude, Codex and Cursor icons in `web/icons/` come from [Lobe Icons](https://github.com/lobehub/lobe-icons) (`@lobehub/icons-static-svg` 1.107.0). The [MIT license](web/icons/LICENSE) covers the contributed icon files. The brand marks identify the apps and retain their respective owners’ trademark rights.
