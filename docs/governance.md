# Repository governance

AgentWrapped is an ESConsulting project in `esconsulting-io` and is private initially.

The initial grants match SugarBun: the `engineers` team has Maintain access and `Ghvstcode` has a direct Admin grant. Organization owners retain their platform permissions. ESConsulting's organization base permission was Read at setup, which also applies to organization members; this is not an Engineers-only repository.

Main follows SugarBun's review pattern: a pull request, one approval, stale approvals dismissed, conversations resolved, no branch deletion or force pushes, and a required CI gate. The check names are AgentWrapped's own tests, rather than SugarBun's native-runtime checks. No main-branch bypass is configured.

Version tags matching `v*` are preserved against update/deletion. Creation is restricted to the same release actors as SugarBun. Repository workflow tokens default to read access and cannot approve pull requests. There is no deployment or package publishing workflow.

This proposal uses Apache-2.0 for code and documentation. Earlier code revisions used MIT, whose historical notice is retained. The ES branding permission is a separate review draft for Wrapped outputs and generator distributions, not general brand use. It requires rights-holder/legal adoption before it becomes operative. Other asset licenses remain separate. Follow the public-release checklist before changing visibility or distributing assets publicly.
