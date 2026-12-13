# Azure Integration Engineering Lab

A local-first reference implementation for an API-to-message integration pattern. It demonstrates request authentication, policy enforcement, message publishing, retries, dead-letter handling, correlation and automated validation, alongside Azure Functions and Bicep deployment artifacts.

> **Scope:** The message broker and API gateway are local emulations of Service Bus and API Management behaviours. The Azure Functions app and Bicep are included and validated statically/unit-wise, but **nothing in this project has been deployed to Azure**. The lab is designed to be runnable without paid cloud services.

## Capabilities

| Capability | Implementation |
|---|---|
| API ingress | FastAPI gateway with JWT and subscription-key checks |
| Authorization | Issuer, audience, expiry and scope validation |
| Messaging | Local broker abstraction with message identity and duplicate handling |
| Reliability | Retry handling, dead-letter routing and failure visibility |
| Processing | Worker and Azure Functions entry point |
| Observability | Correlation identifiers and operational metrics |
| Infrastructure | Bicep resources and APIM policy XML |
| Security validation | Checkov scan with a documented, explicit accepted-findings set |
| Regression coverage | Unit, gateway, broker and end-to-end tests |

## Architecture

```mermaid
graph LR
  CLIENT[ API client ] --> GW[ API gateway / policy layer ]
  GW -->|validated message| BUS[ Local broker abstraction ]
  BUS -->|deliver / retry| WORKER[ Worker / Functions adapter ]
  WORKER --> RESULT[ Processing result ]
  BUS --> DLQ[ Dead-letter queue ]
  GW --> OBS[ Correlation and metrics ]
  INFRA[ Bicep + APIM policy ] -. target deployment definition .-> GW
  INFRA -. target deployment definition .-> WORKER
```

## Quick start

Requirements: Python 3.11+, Bicep CLI and Checkov for the full validation command.

```bash
python -m venv .venv
source .venv/Scripts/activate   # Windows Git Bash
# source .venv/bin/activate    # Linux/macOS
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python scripts/validate.py
```

The full validator runs pytest, builds the Bicep template and verifies that Checkov findings match the accepted set documented in [`docs/RISK_REGISTER.md`](docs/RISK_REGISTER.md). The Microsoft Service Bus emulator is optional and was not used for the supplied run; Docker is required to run that emulator.

## Repository layout

```text
src/integration/   broker, gateway, worker, metrics and core abstractions
function_app.py    Azure Functions adapter
infra/             Bicep infrastructure and APIM policy
tests/             unit and end-to-end tests
scripts/           validation entry point
docs/              architecture and risk register
evidence/          supplied validation evidence
```

## Validation and evidence

The supplied evidence records 38 passing pytest tests, a successful Bicep build and Checkov results matching the eight documented accepted findings on 13 December 2026. A matching accepted set means the policy check behaved as expected; it does not mean those findings are universally safe. Review the risk register before adapting the template. Azure-host execution, real Service Bus/APIM behaviour, the Service Bus emulator and cloud deployment were not validated.

## Security and production considerations

- Replace lab JWT secrets and subscription-key handling with a managed identity / workload identity design and a production-grade issuer/JWKS validation strategy.
- Prefer identity-based storage connections over storage account keys.
- Restrict network access, add health checks and select an appropriate hosting plan before production.
- Reassess every accepted Checkov finding against the target threat model and service topology.
- Add integration tests against real Azure resources only in a controlled, cost-approved subscription.

See [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md), [`docs/RISK_REGISTER.md`](docs/RISK_REGISTER.md) and [`evidence/validation_evidence.json`](evidence/validation_evidence.json).
