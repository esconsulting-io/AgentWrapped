# Public-release checklist

The repository stays private until a maintainer explicitly authorizes a visibility change. This checklist records work still needed for public distribution; creating this repository does not complete those items.

- Confirm the provenance and permission to publish the supplied source code and authoring reference under MIT.
- Clear, replace or remove the music, ES artwork and partner badges listed in THIRD_PARTY_NOTICES.md. Document any approved asset terms separately from MIT. Remove unapproved assets from the history exposed publicly, or publish a clean release repository/history; deleting a working-tree file alone does not erase Git history.
- Verify font family/version attribution against the bundled font files and retain each OFL notice.
- Check source, Git history, examples and release archives for credentials, private paths, personal reports and real usage data. Ignoring outputs does not redact an already committed file.
- Verify a clean clone can collect synthetic data and render on the supported platforms. Real signed-in Cursor export remains a separate interactive check.
- Enable and test external private vulnerability reporting, and establish who owns incoming security reports.
- Review organization base permissions, explicit team/collaborator roles, Actions permissions, protected main and version tags before changing visibility.
- Require passing CI and review for release changes. Publishing packages or a hosted site needs a separate, explicit authorization and workflow review.

The intended public code license is MIT, matching SugarBun. The asset exceptions remain effective unless replaced by documented grants.
