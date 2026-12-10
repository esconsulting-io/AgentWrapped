# Repository governance

AgentWrapped is an ESConsulting project in `esconsulting-io` and is private initially.

The initial grants match SugarBun: the `engineers` team has Maintain access and `Ghvstcode` has a direct Admin grant. Organization owners retain their platform permissions. ESConsulting's organization base permission was Read at setup, which also applies to organization members; this is not an Engineers-only repository.

Main follows SugarBun's review pattern: a pull request, one approval, stale approvals dismissed, conversations resolved, no branch deletion or force pushes, and a required CI gate. The check names are AgentWrapped's own tests, rather than SugarBun's native-runtime checks. No main-branch bypass is configured.

Version tags matching `v*` are preserved against update/deletion. Creation is restricted to the same release actors as SugarBun. Repository workflow tokens default to read access and cannot approve pull requests. There is no deployment or package publishing workflow.

Code and documentation use Apache-2.0. The historical MIT notice for earlier code revisions remains in the package. The [ES Brand Assets License](../licenses/ES-BRAND-ASSETS.md) covers approved ES artwork in Wrapped outputs and compatible generator distributions. Follow the [public-release checklist](public-release.md) before changing visibility or distributing assets publicly.
