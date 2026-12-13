import json, logging, time
from .broker import LockLostError
from .errors import PermanentError, TransientError

log = logging.getLogger("integration.worker")

def jlog(event, **kw): log.info(json.dumps({"event": event, **kw}, sort_keys=True))

class Worker:
    """Queue consumer with retry (abandon -> redelivery), poison handling and metrics."""
    def __init__(self, bus, queue, handler, metrics):
        self.bus, self.queue, self.handler, self.metrics = bus, queue, handler, metrics
    def run_once(self):
        handled = 0
        for msg in self.bus.receive(self.queue, max_messages=10):
            handled += 1
            ctx = dict(message_id=msg.message_id, correlation_id=msg.correlation_id, delivery_count=msg.delivery_count)
            try:
                self.handler(msg.body, msg)
                self.bus.complete(msg); self.metrics.inc("completed"); jlog("completed", **ctx)
            except PermanentError as e:
                self.bus.dead_letter(msg, "PermanentError", str(e)); self.metrics.inc("deadlettered"); jlog("deadlettered", reason=str(e), **ctx)
            except Exception as e:                      # TransientError and anything unexpected: retry
                try: self.bus.abandon(msg)
                except LockLostError: pass
                self.metrics.inc("abandoned"); jlog("abandoned", error=type(e).__name__, **ctx)
        return handled
