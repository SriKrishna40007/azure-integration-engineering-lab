# Architecture

```mermaid
graph TD
  CLIENT[API consumer] --> AUTH[Gateway authentication and authorization]
  AUTH --> LIMIT[Rate limit and request policy]
  LIMIT --> BROKER[Local message broker abstraction]
  BROKER --> WORKER[Worker / Azure Functions adapter]
  WORKER --> RESULT[Processing result]
  BROKER --> RETRY[Retry policy]
  RETRY --> BROKER
  BROKER --> DLQ[Dead-letter queue]
  AUTH --> OBS[Correlation IDs and metrics]
  BICEP[Bicep infrastructure] -. deployment definition .-> FUNC[Azure Functions]
  APIM[APIM policy XML] -. policy artifact .-> AUTH
```

| Component | Responsibility | Boundary |
|---|---|---|
| `src/integration/gateway.py` | Request authentication, authorization and API policy behaviour | Local API gateway equivalent; not Azure API Management |
| `src/integration/broker.py` | Message lifecycle, duplicate handling, retry and dead-letter semantics | Local broker abstraction; not Azure Service Bus |
| `src/integration/worker.py` | Consume and process accepted messages | Local worker implementation |
| `function_app.py` | Azure Functions adapter and trigger/binding integration | Included and statically/unit tested; not hosted on Azure |
| `infra/main.bicep` | Reference Azure resource definitions | Compiled and scanned; not deployed |
| `infra/apim-policy.xml` | API Management policy artifact | XML/policy artifact validation only |
| `tests/` | Broker, gateway, function, infrastructure and end-to-end tests | Local automated tests |

## Message lifecycle

1. A client submits a request to the gateway.
2. The gateway validates the configured client credentials and token claims, including issuer, audience, expiry and required scope.
3. An accepted request is mapped to a message with a stable identity/correlation context.
4. The broker abstraction handles delivery, retry and duplicate semantics.
5. The worker processes the message; exhausted deliveries are routed to the dead-letter path.
6. Correlation and metric data support diagnosis and test assertions.

The exact behaviour is defined by the implementation and tests. The diagram describes the local lab flow, not a claim of full Azure Service Bus or APIM parity.

## Deployment boundary

The Bicep and APIM policy files are reference artifacts. The supplied validation does not create resources, validate live identity configuration, or exercise Azure-hosted Functions, Service Bus or APIM. Review [`RISK_REGISTER.md`](RISK_REGISTER.md) before adapting the infrastructure for a real subscription.
