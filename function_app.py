"""Azure Functions (Python v2 programming model) entry points using the same shared logic.

Bindings are declared exactly as the Functions host expects. These functions have been unit-tested locally by
calling the user functions directly; they have NOT been run on the Azure Functions host or deployed.
"""
import json, logging
import azure.functions as func
from src.integration.core import OrderProcessor, validate_order
from src.integration.errors import PermanentError

app = func.FunctionApp(http_auth_level=func.AuthLevel.FUNCTION)

def _inventory(order):            # replace with a real dependency call; raise TransientError on timeouts
    return None

processor = OrderProcessor(_inventory)

@app.route(route="orders", methods=["POST"])
@app.service_bus_queue_output(arg_name="outmsg", queue_name="orders", connection="ServiceBusConnection")
def submit_order(req: func.HttpRequest, outmsg: func.Out[str]) -> func.HttpResponse:
    try:
        order = validate_order(req.get_json())
    except (ValueError, PermanentError) as e:
        return func.HttpResponse(json.dumps({"error": str(e)}), status_code=400, mimetype="application/json")
    outmsg.set(json.dumps(order))
    return func.HttpResponse(json.dumps({"accepted": order["order_id"]}), status_code=202, mimetype="application/json")

@app.service_bus_queue_trigger(arg_name="message", queue_name="orders", connection="ServiceBusConnection")
def process_order_message(message: func.ServiceBusMessage) -> None:
    body = json.loads(message.get_body().decode("utf-8"))
    logging.info(json.dumps({"event": "processing", "message_id": message.message_id}))
    processor(body)     # PermanentError/exception -> the Functions host abandons; Service Bus dead-letters after MaxDeliveryCount
