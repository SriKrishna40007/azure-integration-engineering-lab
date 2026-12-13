import pytest
from helpers import FakeClock
from src.integration.broker import LocalServiceBus, LockLostError

def make(**kw):
    c = FakeClock(); return LocalServiceBus(clock=c, **kw), c

def test_peek_lock_hides_message_until_lock_expires_then_redelivers():
    bus, c = make(lock_seconds=30)
    bus.send("q", {"a": 1}, message_id="m1")
    m = bus.receive("q")[0]; assert m.delivery_count == 1
    assert bus.receive("q") == []                       # locked
    c.advance(31)
    m2 = bus.receive("q")[0]; assert m2.message_id == "m1" and m2.delivery_count == 2

def test_complete_removes_message_and_stale_token_is_rejected():
    bus, c = make(lock_seconds=30)
    bus.send("q", {}, message_id="m1"); m = bus.receive("q")[0]
    c.advance(31)
    with pytest.raises(LockLostError): bus.complete(m)  # lock expired
    m = bus.receive("q")[0]; bus.complete(m)
    assert bus.counts("q") == {"active": 0, "locked": 0, "dead": 0}

def test_abandon_makes_message_available_immediately_and_increments_delivery_count():
    bus, _ = make()
    bus.send("q", {}, message_id="m1"); m = bus.receive("q")[0]; bus.abandon(m)
    assert bus.receive("q")[0].delivery_count == 2

def test_max_delivery_count_moves_message_to_dead_letter():
    bus, _ = make(max_delivery_count=3)
    bus.send("q", {"x": 1}, message_id="poison")
    for _ in range(3): bus.abandon(bus.receive("q")[0])
    assert bus.receive("q") == []
    dl = bus.dead_letters("q"); assert dl[0]["reason"] == "MaxDeliveryCountExceeded" and dl[0]["message_id"] == "poison"

def test_explicit_dead_letter_records_reason():
    bus, _ = make(); bus.send("q", {}, message_id="m1")
    bus.dead_letter(bus.receive("q")[0], "PermanentError", "bad body")
    assert bus.dead_letters("q")[0]["description"] == "bad body"

def test_duplicate_detection_drops_second_send_with_same_message_id():
    bus, _ = make()
    bus.send("q", {"v": 1}, message_id="same"); bus.send("q", {"v": 2}, message_id="same")
    assert bus.counts("q")["active"] == 1 and bus.duplicates_dropped == 1
    assert bus.receive("q")[0].body == {"v": 1}

def test_renew_lock_extends_visibility_window():
    bus, c = make(lock_seconds=30)
    bus.send("q", {}, message_id="m1"); m = bus.receive("q")[0]
    c.advance(20); bus.renew_lock(m); c.advance(20)
    assert bus.receive("q") == []                       # still locked (renewed)
    bus.complete(m)

def test_messages_are_delivered_in_enqueue_order():
    bus, _ = make()
    for i in range(3): bus.send("q", {"i": i}, message_id=f"m{i}")
    assert [m.body["i"] for m in bus.receive("q", max_messages=3)] == [0, 1, 2]
