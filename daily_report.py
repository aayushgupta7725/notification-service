import os
import time
import resend
from outbox import connect, real_send, fake_send, USE_REAL_EMAIL

WAIT = 10   # seconds, for testing. Use 300 (5 minutes) in real use

db = connect()
count = db.execute(
    "SELECT COUNT(*) FROM outbox WHERE status = 'failed'").fetchone()[0]
message = f"Daily report: {count} failed notification(s)"
key = f"report-{time.strftime('%Y-%m-%d')}-{count}"

if USE_REAL_EMAIL:
    resend.api_key = os.environ["RESEND_API_KEY"]
send = real_send if USE_REAL_EMAIL else fake_send
print("REAL EMAIL MODE" if USE_REAL_EMAIL else "TEST MODE: no real email")

for attempt in range(1, 13):
    try:
        send(os.environ["REPORT_EMAIL"], message, key)
        print("report sent")
        break
    except ConnectionError:
        print("report failed, attempt", attempt)
        if attempt < 12:
            time.sleep(WAIT)
else:
    print("gave up, tomorrow's run will try again")