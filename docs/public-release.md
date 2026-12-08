# Public-release checklist

The repository stays private until a maintainer explicitly authorizes a visibility change. This checklist records work still needed for public distribution; creating this repository does not complete those items.

- Confirm the provenance and authority to publish the supplied source code and authoring reference under Apache-2.0. Retain applicable earlier and third-party notices; this proposal does not revoke prior MIT grants.
- Obtain ES rights-holder/legal approval of the proposed ES Brand Assets License, including its output-sharing, fork redistribution, attribution, paid-service and termination boundaries. Confirm the legal licensor and approve each asset/version in `assets/brand-manifest.json` before making the asset grant operative.
- Clear, replace or remove the music and partner badges listed in THIRD_PARTY_NOTICES.md; they are not covered by the ES grant. ES artwork without confirmed rights also stays unapproved. Remove unapproved assets from the history exposed publicly, or publish a clean release repository/history; deleting a working-tree file alone does not erase Git history.
- Verify font family/version attribution against the bundled font files and retain each OFL notice.
- Check source, Git history, examples and release archives for credentials, private paths, personal reports and real usage data. Ignoring outputs does not redact an already committed file.
- Verify a clean clone can collect synthetic data and render on the supported platforms. Real signed-in Cursor export remains a separate interactive check.
- Enable and test external private vulnerability reporting, and establish who owns incoming security reports.
- Review organization base permissions, explicit team/collaborator roles, Actions permissions, protected main and version tags before changing visibility.
- Require passing CI and review for release changes. Publishing packages or a hosted site needs a separate, explicit authorization and workflow review.

The proposed public code license is Apache-2.0. The ES look is intended to remain available for approved Wrapped uses through a separate, limited asset permission. That grant is not operative until adopted; the brand assets are not open-source assets. Other asset exceptions remain effective unless replaced by documented grants.
