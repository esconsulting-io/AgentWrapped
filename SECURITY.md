# Security policy

Do not put credentials, raw agent logs, personal usage data or exploit details in issues, pull requests or CI artifacts.

While the repository is private, contact an ESConsulting repository maintainer through an existing private channel to coordinate a report. A public reporting email and response SLA have not been established. Before public release, maintainers must enable and test GitHub private vulnerability reporting at the repository's Security tab; do not assume external intake works until that is verified.

Include the commit, operating system, a minimal synthetic reproducer, impact and redacted diagnostics. Review generated reports before sharing: counts and time patterns may themselves be private, and fact sheets can contain local paths.

AgentWrapped reads local agent stores and parses exported data. Keep dependencies and the operating system browser current. Rendering uses headless Chromium on generated local HTML. The optional Cursor export opens cursor.com in the user's existing browser; no login token is read by that export path.

This project is prerelease. There is no promised backport or long-term support window.
