# Contributing

Open an issue with the version/commit, operating system, a minimal reproducer and expected behavior. Use synthetic or redacted data. For vulnerabilities, follow [SECURITY.md](SECURITY.md).

Use Python 3.11+ and run:

```sh
python3 -m unittest discover -s tests -v
python3 -m compileall -q scripts tests
```

Rendering changes also need the Playwright/FFmpeg setup in the README and a synthetic story render. Check the resulting cards and video. Do not use someone's real logs in CI or upload personal previews to a PR.

Keep counting changes grounded in a failing regression case. Preserve original measurements when adding a user override, and explain missing or approximate data in the fact sheet. Keep collection local and browser/network actions explicit.

Contributions to project code and documentation are reviewed under [Apache-2.0](LICENSE). Contributors must have the rights to submit their work. The [ES Brand Assets License](licenses/ES-BRAND-ASSETS.md) applies to the existing artwork approved in the [asset manifest](assets/brand-manifest.json). New or revised ES artwork requires separate approval. Font, partner and music terms in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) still apply. No CLA is introduced here.

Main requires a pull request, one approval, resolved review conversations and passing CI. Maintainers manage release tags. No deployment or public package release is configured.
