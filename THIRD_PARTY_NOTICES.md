# Third-party and asset notices

The root Apache-2.0 license covers AgentWrapped's code and documentation. [BRANDING.md](BRANDING.md) summarizes the separate [ES Brand Assets License](licenses/ES-BRAND-ASSETS.md) for approved ES artwork. The other bundled assets retain their own terms.

## Fonts

The bundled font families are Anybody, Big Shoulders Display, Dela Gothic One, Fraunces, Geist, Geist Mono, Instrument Serif and Unbounded. Their upstream SIL Open Font License notices are retained individually in [licenses/fonts](licenses/fonts), with source URLs and upstream blob IDs in `sources.json`. The original supplied notice also remains in `assets/fonts/OFL-LICENSE.txt`.

Retain those notices when redistributing fonts. Font licenses and reserved font names remain independent of the project's software license. Before a public release, compare the bundled font files with their upstream family/version attribution.

## Reference theme and music

| Files | License or clearance |
|---|---|
| `assets/logos/` | Approved ES Consulting logos under the ES Brand Assets License. |
| `assets/crew/` | Approved ES acorn crew illustrations under the ES Brand Assets License. |
| `assets/partners/` | Partner badges and marks supplied with the reference theme. Their presence is not a grant of trademark or redistribution rights. |
| `assets/music/es-wrapped-music.mp3` | Supplied soundtrack. No redistribution license was included in the source bundle; clear it or replace/remove it before public release. |

Before a public release, document the terms for redistributing the partner badges and soundtrack and for including them in user-shared Wrapped outputs. The `--no-music` and `--no-partners` flags apply to rendered output only.

The [asset manifest](assets/brand-manifest.json) lists the logo and crew file versions covered by the ES Brand Assets License. The historical MIT notice for earlier code revisions is in [licenses/LEGACY-MIT.txt](licenses/LEGACY-MIT.txt).

## Rendering tools

Playwright and Chromium are installed separately. FFmpeg is an external executable whose applicable license depends on its build. No Playwright, Chromium or FFmpeg binary is vendored here. Follow their own terms when distributing an installer or binary bundle.

## Agent launcher icons

The Claude, Codex and Cursor icons in `web/icons/` come from [Lobe Icons](https://github.com/lobehub/lobe-icons) (`@lobehub/icons-static-svg` 1.107.0). The [MIT license](web/icons/LICENSE) covers the contributed icon files. The brand marks identify the apps and retain their respective owners’ trademark rights.
