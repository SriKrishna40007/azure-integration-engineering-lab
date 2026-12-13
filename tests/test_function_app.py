import json
import azure.functions as func
import function_app

_FUNCS = {f.get_function_name(): f for f in function_app.app.get_functions()}   # build once: the SDK rejects a second build

def fns():
    return _FUNCS

def bindings(name):
    return {b["type"]: b for b in json.loads(fns()[name].get_function_json())["bindings"]}

def test_http_function_has_http_trigger_and_service_bus_output():
    b = bindings("submit_order")
    assert [m.lower() for m in b["httpTrigger"]["methods"]] == ["post"] and b["httpTrigger"]["route"] == "orders" and b["httpTrigger"]["authLevel"] == "FUNCTION"
    assert b["serviceBus"]["queueName"] == "orders" and b["serviceBus"]["connection"] == "ServiceBusConnection" and b["serviceBus"]["direction"].lower() == "out"

def test_queue_function_has_service_bus_trigger_with_identity_connection_name():
    b = bindings("process_order_message")
    assert b["serviceBusTrigger"]["queueName"] == "orders" and b["serviceBusTrigger"]["connection"] == "ServiceBusConnection"

class Out:
    value = None
    def set(self, v): self.value = v
    def get(self): return self.value

def req(body):
    return func.HttpRequest("POST", "/api/orders", body=json.dumps(body).encode(), headers={"Content-Type": "application/json"})

def test_submit_order_accepts_valid_and_sets_queue_output():
    out = Out(); r = fns()["submit_order"].get_user_function()(req({"order_id": "ORD-1", "sku": "S", "quantity": 2}), out)
    assert r.status_code == 202 and json.loads(out.value)["order_id"] == "ORD-1"

def test_submit_order_rejects_invalid_and_sets_no_output():
    out = Out(); r = fns()["submit_order"].get_user_function()(req({"order_id": "x", "sku": "S", "quantity": 0}), out)
    assert r.status_code == 400 and out.value is None

def test_queue_trigger_processes_message_body():
    class Msg:      # minimal stand-in: the SDK's ServiceBusMessage is abstract and is created by the Functions host
        message_id = "m2"
        def get_body(self): return json.dumps({"order_id": "ORD-2", "sku": "S", "quantity": 1}).encode()
    msg = Msg()
    fns()["process_order_message"].get_user_function()(msg)
    assert function_app.processor.processed["ORD-2"]["status"] == "reserved"
