import json, logging
from helpers import FakeClock, token, SECRET
from fastapi.testclient import TestClient
from src.integration.broker import LocalServiceBus
from src.integration.core import OrderProcessor
from src.integration.errors import TransientError
from src.integration.gateway import Settings, create_app
from src.integration.metrics import Metrics
from src.integration.worker import Worker

KEY = "sub-key-abcdefghijklmnop"
def build(inventory, max_delivery=4):
    clock = FakeClock(); bus = LocalServiceBus(clock=clock, max_delivery_count=max_delivery); m = Metrics()
    app = create_app(bus, m, Settings(subscription_keys={KEY: "partner-a"}, jwt_secret=SECRET, clock=clock))
    proc = OrderProcessor(inventory)
    return TestClient(app), bus, m, Worker(bus, "orders", proc, m), proc, clock

def post(c, **o):
    body = {"order_id": "ORD-7", "sku": "SKU-1", "quantity": 2}; body.update(o)
    return c.post("/orders", json=body, headers={"Ocp-Apim-Subscription-Key": KEY, "Authorization": "Bearer " + token()})

def test_happy_path_api_to_queue_to_handler():
    c, bus, m, w, proc, _ = build(lambda o: None)
    assert post(c).status_code == 202
    assert w.run_once() == 1
    assert proc.processed["ORD-7"]["status"] == "reserved" and bus.counts("orders") == {"active": 0, "locked": 0, "dead": 0}
    assert m.get("completed") == 1

def test_transient_failure_is_retried_and_eventually_succeeds():
    calls = {"n": 0}
    def flaky(order):
        calls["n"] += 1
        if calls["n"] < 3: raise TransientError("inventory timeout")
    c, bus, m, w, proc, _ = build(flaky)
    post(c)
    for _ in range(3): w.run_once()
    assert calls["n"] == 3 and "ORD-7" in proc.processed and m.get("abandoned") == 2 and m.get("completed") == 1

def test_persistent_failure_ends_in_dead_letter_queue_after_max_deliveries():
    def down(order): raise TransientError("inventory down")
    c, bus, m, w, proc, _ = build(down, max_delivery=3)
    post(c)
    for _ in range(5): w.run_once()
    dl = bus.dead_letters("orders")
    assert len(dl) == 1 and dl[0]["reason"] == "MaxDeliveryCountExceeded" and "ORD-7" not in proc.processed

def test_invalid_message_is_dead_lettered_immediately_without_retry():
    c, bus, m, w, proc, _ = build(lambda o: None)
    bus.send("orders", {"order_id": "bad id", "sku": "x", "quantity": 1}, message_id="m-bad", correlation_id="corr-1")
    w.run_once()
    dl = bus.dead_letters("orders")
    assert dl[0]["reason"] == "PermanentError" and dl[0]["delivery_count"] == 1 and m.get("deadlettered") == 1

def test_redelivery_after_lock_expiry_is_idempotent():
    c, bus, m, w, proc, clock = build(lambda o: None)
    post(c)
    msg = bus.receive("orders")[0]             # consumer crashes: never completes
    clock.advance(31)
    w.run_once(); w.run_once()
    assert list(proc.processed) == ["ORD-7"] and bus.counts("orders")["active"] == 0

def test_structured_logs_carry_correlation_id(caplog):
    caplog.set_level(logging.INFO)
    c, bus, m, w, proc, _ = build(lambda o: None)
    c.post("/orders", json={"order_id": "ORD-9", "sku": "S", "quantity": 1}, headers={"Ocp-Apim-Subscription-Key": KEY, "Authorization": "Bearer " + token(), "x-correlation-id": "corr-xyz"})
    w.run_once()
    events = [json.loads(r.message) for r in caplog.records if r.message.startswith("{")]
    assert {"accepted", "completed"} <= {e["event"] for e in events}
    assert all(e["correlation_id"] == "corr-xyz" for e in events)
