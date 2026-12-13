import threading
from collections import Counter

class Metrics:
    def __init__(self):
        self._c, self._lock = Counter(), threading.Lock()
    def inc(self, name, n=1):
        with self._lock: self._c[name] += n
    def get(self, name): return self._c[name]
    def render(self):
        with self._lock:
            return "".join(f"integration_{k}_total {v}\n" for k, v in sorted(self._c.items()))
