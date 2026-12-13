"""Shared validation and business handler used by both the FastAPI gateway and the Azure Functions entry points."""
import re
from .errors import PermanentError, TransientError

ORDER_ID = re.compile(r"^[A-Za-z0-9-]{3,40}$")

def validate_order(doc):
    if not isinstance(doc, dict): raise PermanentError("body must be an object")
    oid, sku, qty = doc.get("order_id"), doc.get("sku"), doc.get("quantity")
    if not isinstance(oid, str) or not ORDER_ID.match(oid): raise PermanentError("invalid order_id")
    if not isinstance(sku, str) or not sku.strip(): raise PermanentError("invalid sku")
    if not isinstance(qty, int) or isinstance(qty, bool) or not 1 <= qty <= 1000: raise PermanentError("quantity must be 1..1000")
    return {"order_id": oid, "sku": sku.strip(), "quantity": qty}

class OrderProcessor:
    """Idempotent order handler; `inventory` is an injected dependency that may raise TransientError."""
    def __init__(self, inventory):
        self.inventory, self.processed = inventory, {}
    def __call__(self, body, message=None):
        order = validate_order(body)
        if order["order_id"] in self.processed: return self.processed[order["order_id"]]   # idempotent replay
        self.inventory(order)                                                              # may raise TransientError
        self.processed[order["order_id"]] = {"order_id": order["order_id"], "status": "reserved"}
        return self.processed[order["order_id"]]
