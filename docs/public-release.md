# Public-release checklist

A maintainer must explicitly authorize the visibility change.

- Confirm the provenance and authority to publish the supplied source code and authoring reference under Apache-2.0. Retain the historical MIT notice and applicable third-party notices.
- Verify that the ES artwork shipped in the release matches the file digests approved in the [asset manifest](../assets/brand-manifest.json). Include the [ES Brand Assets License](../licenses/ES-BRAND-ASSETS.md) and its notices.
- Document public redistribution and output-sharing permissions for the soundtrack and partner badges listed in [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md). If any released files lack clearance, exclude them from the public Git history and package.
- Verify font family/version attribution against the bundled font files and retain each OFL notice.
- Check source, Git history, examples and release archives for credentials, private paths, personal reports and real usage data. Ignoring outputs does not redact an already committed file.
- Verify a clean clone can collect synthetic data and render on the supported platforms. Real signed-in Cursor export remains a separate interactive check.
- Enable and test external private vulnerability reporting, and establish who owns incoming security reports.
- Review organization base permissions, explicit team/collaborator roles, Actions permissions, protected main and version tags before changing visibility.
- Require passing CI and review for release changes. Publishing packages or a hosted site needs a separate, explicit authorization and workflow review.
