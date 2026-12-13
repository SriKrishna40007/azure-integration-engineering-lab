import pytest
from fastapi.testclient import TestClient
from helpers import FakeClock, token, SECRET
from src.integration.broker import LocalServiceBus
from src.integration.gateway import Settings, create_app
from src.integration.metrics import Metrics

KEY = "sub-key-abcdefghijklmnop"
ORDER = {"order_id": "ORD-1001", "sku": "SKU-RED", "quantity": 3}

@pytest.fixture
def env():
    clock = FakeClock(); bus = LocalServiceBus(clock=clock); m = Metrics()
    app = create_app(bus, m, Settings(subscription_keys={KEY: "partner-a"}, jwt_secret=SECRET, rate_limit_per_minute=3, clock=clock))
    return TestClient(app), bus, m, clock

def hdr(**kw):
    h = {"Ocp-Apim-Subscription-Key": KEY, "Authorization": "Bearer " + token()}; h.update(kw); return h

def test_accepts_valid_request_and_enqueues_with_correlation_id(env):
    c, bus, m, _ = env
    r = c.post("/orders", json=ORDER, headers=hdr(**{"x-correlation-id": "corr-123"}))
    assert r.status_code == 202 and r.json()["correlation_id"] == "corr-123" and r.headers["x-correlation-id"] == "corr-123"
    msg = bus.receive("orders")[0]
    assert msg.body == ORDER and msg.correlation_id == "corr-123" and msg.properties["subscriber"] == "partner-a"

def test_generates_correlation_id_when_absent(env):
    c, *_ = env
    assert len(c.post("/orders", json=ORDER, headers=hdr()).json()["correlation_id"]) >= 32

def test_rejects_missing_or_wrong_subscription_key(env):
    c, bus, *_ = env
    assert c.post("/orders", json=ORDER, headers={"Authorization": "Bearer " + token()}).status_code == 401
    assert c.post("/orders", json=ORDER, headers=hdr(**{"Ocp-Apim-Subscription-Key": "nope"})).status_code == 401
    assert bus.counts("orders")["active"] == 0

@pytest.mark.parametrize("bad", [token(secret="x" * 40), token(aud="api://other"), token(iss="https://evil.test/"), token(exp_in=-10)])
def test_rejects_invalid_tokens(env, bad):
    c, *_ = env
    assert c.post("/orders", json=ORDER, headers=hdr(Authorization="Bearer " + bad)).status_code == 401

def test_missing_bearer_is_401_and_wrong_scope_is_403(env):
    c, *_ = env
    assert c.post("/orders", json=ORDER, headers={"Ocp-Apim-Subscription-Key": KEY}).status_code == 401
    assert c.post("/orders", json=ORDER, headers=hdr(Authorization="Bearer " + token(scp="orders.read"))).status_code == 403

@pytest.mark.parametrize("body", [{"order_id": "x", "sku": "a", "quantity": 1}, {"order_id": "ORD-1", "sku": "a", "quantity": 0},
                                  {"order_id": "ORD-1", "sku": "", "quantity": 1}, {"order_id": "ORD-1", "sku": "a", "quantity": 5000}, {}])
def test_request_validation_returns_422_and_enqueues_nothing(env, body):
    c, bus, *_ = env
    assert c.post("/orders", json=body, headers=hdr()).status_code == 422 and bus.counts("orders")["active"] == 0

def test_rate_limit_returns_429_with_retry_after_then_recovers(env):
    c, _, _, clock = env
    for i in range(3): assert c.post("/orders", json={**ORDER, "order_id": f"ORD-{i:03d}"}, headers=hdr()).status_code == 202
    r = c.post("/orders", json={**ORDER, "order_id": "ORD-999"}, headers=hdr())
    assert r.status_code == 429 and int(r.headers["Retry-After"]) >= 1
    clock.advance(61)
    assert c.post("/orders", json={**ORDER, "order_id": "ORD-998"}, headers=hdr()).status_code == 202

def test_duplicate_order_id_is_idempotent(env):
    c, bus, *_ = env
    a = c.post("/orders", json=ORDER, headers=hdr()); b = c.post("/orders", json=ORDER, headers=hdr())
    assert a.json()["message_id"] == b.json()["message_id"] and bus.counts("orders")["active"] == 1

def test_metrics_endpoint_exposes_counters(env):
    c, *_ = env
    c.post("/orders", json=ORDER, headers=hdr()); c.post("/orders", json=ORDER, headers={})
    txt = c.get("/metrics").text
    assert "integration_accepted_total 1" in txt and "integration_rejected_no_key_total 1" in txt
