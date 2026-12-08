# Third-party and asset notices

The root MIT license covers AgentWrapped's project code and documentation. It does not replace third-party licenses or grant rights to brand assets, music or trademarks.

## Fonts

The bundled font families are Anybody, Big Shoulders Display, Dela Gothic One, Fraunces, Geist, Geist Mono, Instrument Serif and Unbounded. Their upstream SIL Open Font License notices are retained individually in [licenses/fonts](licenses/fonts), with source URLs and upstream blob IDs in `sources.json`. The original supplied notice also remains in `assets/fonts/OFL-LICENSE.txt`.

Retain those notices when redistributing fonts. Font licenses and reserved font names remain independent of the project's MIT license. Before a public release, compare the bundled font files with their upstream family/version attribution.

## Reference theme and music

| Files | Status in this private repository |
|---|---|
| `assets/logos/` | ES Consulting logos. Excluded from the code license; trademark and artwork permissions are separate. |
| `assets/crew/` | Supplied ES reference illustrations. Redistribution terms need owner confirmation before public release. |
| `assets/partners/` | Partner badges and marks supplied with the reference theme. Their presence is not a grant of trademark or redistribution rights. |
| `assets/music/es-wrapped-music.mp3` | Supplied soundtrack. No redistribution license was included in the source bundle; clear it or replace/remove it before public release. |

Keeping these assets in a private working repository does not establish a public redistribution grant. A public release must document approved terms or replace the affected assets. `--no-music` and `--no-partners` omit those elements from rendered output; they do not remove files from a repository or release archive.

## Rendering tools

Playwright and Chromium are installed separately. FFmpeg is an external executable whose applicable license depends on its build. No Playwright, Chromium or FFmpeg binary is vendored here. Follow their own terms when distributing an installer or binary bundle.
