# Security policy

## Intended use

This repository is an educational and portfolio engineering lab. Unless a component is explicitly documented otherwise, local mocks and reference infrastructure are not production-ready services. Do not connect the lab to production identities, data or cloud subscriptions without an independent security review.

## Reporting a vulnerability

Do not publish working exploit details, credentials or personal data in a public issue. Use GitHub's private vulnerability reporting feature if it is enabled for this repository. Otherwise, contact the repository owner through a private channel before sharing sensitive details.

## Secret handling

- Use local environment variables or an untracked `.env` file for development secrets.
- Use placeholders in examples and test-only values in automated tests.
- Rotate any credential that may have been committed or exposed; deleting it from the latest commit does not invalidate it.
- Never upload production data, private keys, tokens, connection strings or cloud state files.
