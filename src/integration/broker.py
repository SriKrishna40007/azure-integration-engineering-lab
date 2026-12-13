"""LocalServiceBus: a small SQLite-backed EMULATOR of Azure Service Bus queue semantics.

Implemented semantics: peek-lock receive, lock expiry and re-delivery, delivery count, max delivery count with
automatic dead-lettering, explicit dead-lettering with reason, complete/abandon/renew, duplicate detection by
MessageId. It is NOT the real service and does not emulate topics, sessions, scheduled messages or AMQP.
"""
import json, sqlite3, threading, time, uuid
from dataclasses import dataclass, field

@dataclass
class Message:
    queue: str
    message_id: str
    body: dict
    correlation_id: str | None
    delivery_count: int
    lock_token: str | None = None
    properties: dict = field(default_factory=dict)

class LockLostError(Exception): pass

class LocalServiceBus:
    def __init__(self, path=":memory:", clock=time.time, lock_seconds=30.0, max_delivery_count=5):
        self.clock, self.lock_seconds, self.max_delivery_count = clock, lock_seconds, max_delivery_count
        self._db = sqlite3.connect(path, check_same_thread=False); self._mu = threading.RLock()
        self._db.execute("""create table if not exists messages(
            seq integer primary key autoincrement, queue text, message_id text, body text, correlation_id text,
            properties text, state text, delivery_count integer default 0, lock_token text, lock_until real,
            dead_reason text, dead_description text, enqueued_at real, unique(queue, message_id))""")
        self.duplicates_dropped = 0

    def send(self, queue, body, message_id=None, correlation_id=None, properties=None):
        message_id = message_id or str(uuid.uuid4())
        with self._mu:
            row = self._db.execute("select 1 from messages where queue=? and message_id=?", (queue, message_id)).fetchone()
            if row:
                self.duplicates_dropped += 1; return message_id          # duplicate detection
            self._db.execute("insert into messages(queue,message_id,body,correlation_id,properties,state,enqueued_at) values(?,?,?,?,?,'active',?)",
                             (queue, message_id, json.dumps(body), correlation_id, json.dumps(properties or {}), self.clock()))
            self._db.commit()
        return message_id

    def receive(self, queue, max_messages=1):
        out, now = [], self.clock()
        with self._mu:
            rows = self._db.execute("""select seq,message_id,body,correlation_id,properties,delivery_count from messages
                where queue=? and (state='active' or (state='locked' and lock_until<=?)) order by seq limit ?""",
                (queue, now, max_messages * 4)).fetchall()
            for seq, mid, body, cid, props, dc in rows:
                if len(out) >= max_messages: break
                if dc + 1 > self.max_delivery_count:
                    self._db.execute("update messages set state='dead',dead_reason='MaxDeliveryCountExceeded',dead_description=? where seq=?",
                                     (f"delivery count exceeded {self.max_delivery_count}", seq)); continue
                token = str(uuid.uuid4())
                self._db.execute("update messages set state='locked',delivery_count=?,lock_token=?,lock_until=? where seq=?",
                                 (dc + 1, token, now + self.lock_seconds, seq))
                out.append(Message(queue, mid, json.loads(body), cid, dc + 1, token, json.loads(props)))
            self._db.commit()
        return out

    def _check(self, msg):
        row = self._db.execute("select state,lock_token,lock_until from messages where queue=? and message_id=?", (msg.queue, msg.message_id)).fetchone()
        if not row or row[0] != "locked" or row[1] != msg.lock_token or row[2] <= self.clock():
            raise LockLostError(f"lock lost for {msg.message_id}")

    def complete(self, msg):
        with self._mu:
            self._check(msg)
            self._db.execute("delete from messages where queue=? and message_id=?", (msg.queue, msg.message_id)); self._db.commit()

    def abandon(self, msg):
        with self._mu:
            self._check(msg)
            self._db.execute("update messages set state='active',lock_token=null,lock_until=null where queue=? and message_id=?", (msg.queue, msg.message_id)); self._db.commit()

    def dead_letter(self, msg, reason, description=""):
        with self._mu:
            self._check(msg)
            self._db.execute("update messages set state='dead',lock_token=null,dead_reason=?,dead_description=? where queue=? and message_id=?",
                             (reason, description, msg.queue, msg.message_id)); self._db.commit()

    def renew_lock(self, msg):
        with self._mu:
            self._check(msg)
            self._db.execute("update messages set lock_until=? where queue=? and message_id=?", (self.clock() + self.lock_seconds, msg.queue, msg.message_id)); self._db.commit()

    def dead_letters(self, queue):
        rows = self._db.execute("select message_id,body,dead_reason,dead_description,delivery_count from messages where queue=? and state='dead' order by seq", (queue,)).fetchall()
        return [dict(message_id=r[0], body=json.loads(r[1]), reason=r[2], description=r[3], delivery_count=r[4]) for r in rows]

    def counts(self, queue):
        out = {"active": 0, "locked": 0, "dead": 0}
        for st, n in self._db.execute("select state,count(*) from messages where queue=? group by state", (queue,)): out[st] = n
        return out
