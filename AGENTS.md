# AgentWrapped development

- Read README.md, SECURITY.md and THIRD_PARTY_NOTICES.md before changing collection or distribution behavior.
- Never commit personal reports, usage exports, raw agent logs, credentials or real user fixtures. Use synthetic data in tests and CI.
- Run `python3 -m unittest discover -s tests -v` and `python3 -m compileall -q scripts tests` after code changes. Render a synthetic story after renderer/template changes.
- Preserve the Codex inherited-history regression cases and the distinction between observed usage and user-provided estimates.
- Keep browser export opt-in. Do not introduce automatic uploads of logs, reports or credentials.
- Do not change repository visibility without explicit maintainer authorization. Do not deploy a service/site without two explicit confirmations from the user.
