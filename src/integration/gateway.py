"""API gateway implementing the policies an Azure API Management inbound pipeline would apply.

This is a local stand-in for APIM (see infra/apim-policy.xml for the real policy definition); it is not APIM.
Policies: subscription key, JWT validation with required scope, rate limit by key, request validation,
correlation-id propagation, API-to-message hand-off. Lab uses HS256; production should use Entra ID (RS256 via JWKS).
"""
import hmac, json, logging, time, uuid
from dataclasses import dataclass, field
import jwt
from fastapi import FastAPI, Header, HTTPException, Request, Response
from fastapi.responses import JSONResponse, PlainTextResponse
from pydantic import BaseModel, Field, field_validator

log = logging.getLogger("integration.gateway")

@dataclass
class Settings:
    subscription_keys: dict                     # key -> subscriber name
    jwt_secret: str
    issuer: str = "https://login.example.test/"
    audience: str = "api://orders"
    required_scope: str = "orders.write"
    rate_limit_per_minute: int = 30
    queue: str = "orders"
    clock: object = time.time

class OrderIn(BaseModel):
    order_id: str = Field(pattern=r"^[A-Za-z0-9-]{3,40}$")
    sku: str = Field(min_length=1, max_length=64)
    quantity: int = Field(ge=1, le=1000)

def create_app(bus, metrics, s: Settings):
    app = FastAPI(title="Orders API (APIM-equivalent gateway)")
    hits = {}

    def check_rate(key):
        now = s.clock(); window = [t for t in hits.get(key, []) if now - t < 60]
        if len(window) >= s.rate_limit_per_minute:
            retry = int(60 - (now - window[0])) + 1
            raise HTTPException(429, "rate limit exceeded", headers={"Retry-After": str(retry)})
        window.append(now); hits[key] = window

    @app.get("/health")
    def health(): return {"status": "ok"}

    @app.get("/metrics", response_class=PlainTextResponse)
    def prom(): return metrics.render()

    @app.post("/orders", status_code=202)
    def submit(order: OrderIn, request: Request, response: Response,
               ocp_apim_subscription_key: str | None = Header(default=None),
               authorization: str | None = Header(default=None),
               x_correlation_id: str | None = Header(default=None)):
        cid = x_correlation_id or str(uuid.uuid4()); response.headers["x-correlation-id"] = cid
        sub = next((n for k, n in s.subscription_keys.items() if ocp_apim_subscription_key and hmac.compare_digest(k, ocp_apim_subscription_key)), None)
        if not sub:
            metrics.inc("rejected_no_key"); raise HTTPException(401, "invalid subscription key", headers={"x-correlation-id": cid})
        if not authorization or not authorization.lower().startswith("bearer "):
            metrics.inc("rejected_no_token"); raise HTTPException(401, "missing bearer token", headers={"x-correlation-id": cid})
        try:
            claims = jwt.decode(authorization[7:], s.jwt_secret, algorithms=["HS256"], audience=s.audience, issuer=s.issuer, options={"require": ["exp", "iss", "aud"]})
        except jwt.PyJWTError:
            metrics.inc("rejected_bad_token"); raise HTTPException(401, "invalid token", headers={"x-correlation-id": cid})
        if s.required_scope not in str(claims.get("scp", "")).split():
            metrics.inc("rejected_scope"); raise HTTPException(403, "insufficient scope", headers={"x-correlation-id": cid})
        check_rate(sub)
        mid = bus.send(s.queue, order.model_dump(), message_id=order.order_id, correlation_id=cid, properties={"subscriber": sub, "caller": claims.get("sub")})
        metrics.inc("accepted"); log.info(json.dumps({"event": "accepted", "message_id": mid, "correlation_id": cid, "subscriber": sub}))
        return {"message_id": mid, "correlation_id": cid}

    return app
