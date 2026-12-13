import time, jwt
class FakeClock:
    def __init__(self, t=1_000_000.0): self.t = t
    def __call__(self): return self.t
    def advance(self, s): self.t += s
# Fixed, non-production test fixture only. Never reuse this value outside tests.
SECRET = "lab-secret-lab-secret-lab-secret-123456"
ISS, AUD = "https://login.example.test/", "api://orders"
def token(scp="orders.write", exp_in=300, secret=SECRET, aud=AUD, iss=ISS, now=None):
    now = now or time.time()
    return jwt.encode({"sub": "svc-client", "scp": scp, "iss": iss, "aud": aud, "iat": int(now), "exp": int(now) + exp_in}, secret, algorithm="HS256")
