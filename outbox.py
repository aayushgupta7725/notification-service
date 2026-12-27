import sqlite3
import time
import random
import os
import sys
import resend
from dotenv import load_dotenv
from resend.http_client_requests import RequestsClient

USE_REAL_EMAIL = False
resend.default_http_client = RequestsClient(timeout=10)
load_dotenv()

def connect(path="outbox.db"):
    db = sqlite3.connect(path, isolation_level=None)  # save each statement at once
    db.execute("""
        CREATE TABLE IF NOT EXISTS outbox (
            id              INTEGER PRIMARY KEY,
            message         TEXT,
            priority        INTEGER,                 -- 1 = high, 2 = low
            status          TEXT DEFAULT 'pending',
            attempts        INTEGER DEFAULT 0,
            recipient       TEXT,
            created_at      REAL,
            expires_at      REAL,
            next_attempt_at REAL,
            claimed_at      REAL
        )""")
    return db


def add(db, recipient, message, priority, expires_in=None):
    now = time.time()
    expires_at = None if expires_in is None else now + expires_in
    db.execute(
        "INSERT INTO outbox (recipient, message, priority, created_at, next_attempt_at, expires_at) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (recipient, message, priority, now, now, expires_at))


def claim_next_row(db, max_priority):
    now = time.time()
    db.execute("""
        UPDATE outbox
        SET status = 'expired'
        WHERE status = 'pending' AND expires_at <= ?
    """, (now,))

    rows = db.execute("""
        UPDATE outbox
        SET status = 'processing', claimed_at = ?, attempts = attempts + 1
        WHERE id = (
            SELECT id FROM outbox
            WHERE status = 'pending' AND next_attempt_at <= ?
              AND (expires_at IS NULL OR expires_at > ? 
              AND priority <= ?)
            ORDER BY priority, created_at
            LIMIT 1
        )
        RETURNING id, recipient, message, attempts
    """, (now, now, now, max_priority)).fetchall()
    return rows[0] if rows else None


def mark_failed_attempt(db, row_id, attempts):
    if attempts >= 8:
        db.execute("UPDATE outbox SET status = 'failed' WHERE id = ?",
                   (row_id,))
        print("ALERT: gave up on row", row_id)
    else:
        delay = 30 * 2**(attempts-1)          # seconds, using attempts
        db.execute("UPDATE outbox SET status = 'pending', next_attempt_at = ? "
                   "WHERE id = ?", (time.time() + delay, row_id))


sent_keys = set()   # the provider's memory of what it has sent

def fake_send(recipient, message, key):
    time.sleep(10)
    if random.random() < 0.3:
        raise ConnectionError("provider failed")   # nothing was sent
    if key in sent_keys:
        print("provider: already sent, skipping key", key)
        return
    print("provider: delivering", message)
    sent_keys.add(key)

def real_send(recipient, message, key):
    try:
        resend.Emails.send(
            {"from": "onboarding@resend.dev",
             "to": [recipient],
             "subject": message,
             "text": message},
            {"idempotency_key": f"outbox/{key}"})
    except resend.exceptions.ResendError as e:   # includes timeouts
        raise ConnectionError(e)                 # so your retry code handles it
    print("resend: accepted", message)


def process_one(db, max_priority):
    row = claim_next_row(db, max_priority)
    if row is None:
        return False
    row_id, recipient, message, attempts = row
    try:
        send = real_send if USE_REAL_EMAIL else fake_send
        send(recipient, message, row_id)
    except ConnectionError:
        print("failed:", message, "attempt", attempts)
        mark_failed_attempt(db,row_id, attempts)
    else:
        db.execute("UPDATE outbox SET status = 'sent' WHERE id = ?", (row_id,))
        print("sent: ", message)
    return True

LEASE = 20  

def release_stuck_rows(db):

    db.execute("UPDATE outbox SET status = 'failed'"
               "WHERE status = 'processing' AND claimed_at < ?"
                "AND attempts >= 8",(time.time()-LEASE,))
    
    db.execute("UPDATE outbox SET status = 'pending' "
               "WHERE status = 'processing' AND claimed_at < ?",
               (time.time() - LEASE,))



if __name__ == "__main__":
    db = connect("outbox.db")   # temporary database, fresh on every run
    if USE_REAL_EMAIL:
        resend.api_key = os.environ["RESEND_API_KEY"]
        print("*** REAL EMAIL MODE ***")
    else:
        print("*** TEST MODE: no real email will be sent ***")
    max_priority = 1 if "urgent" in sys.argv else 2
    print("Taking priority up to", max_priority)
    while True:
        release_stuck_rows(db)
        if not process_one(db, max_priority):
            time.sleep(10)             # wait, then look again

        