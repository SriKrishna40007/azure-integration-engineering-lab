# Contributing

Thanks for helping improve this engineering lab. Keep contributions reproducible, scoped and evidence-based.

## Before submitting

1. Read the project README, architecture notes, risk register and stated limitations.
2. Create and activate a virtual environment; install the pinned requirements.
3. Run the documented validation command (`python scripts/validate.py`).
4. Add or update tests for behaviour changes. Do not weaken assertions merely to make a check pass.
5. Regenerate validation evidence when the implementation or test suite changes.
6. Never commit credentials, tokens, private keys, local databases, virtual environments or generated runtime caches.

## Pull request expectations

- Explain the problem and the design choice.
- Describe security and compatibility implications.
- Include test commands and actual results from the submitted revision.
- Update documentation and known limitations when behaviour changes.
- Keep cloud deployment optional unless the change explicitly introduces a separately documented, cost-approved deployment path.
