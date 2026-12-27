# Notification Service

An online shop sends messages (order placed, password reset, sale) through an outside provider (Resend, for email).

## The problem

- About 100,000 notifications a day. A sale creates 50,000 at once.
- The provider is slow (about 200 ms per call) and sometimes fails or goes down.
- Checkout must stay fast.
- An order confirmation must never be silently lost.
- Old, useless messages should not be sent.

## Solution implemented

| What can go wrong | What we do | Technical name |
|---|---|---|
| Sending fails | Try again, waiting longer each time (30s, 1 min, 2 min...). Stop after 8 tries and mark `failed`. | Retry with backoff |
| Worker crashes while sending | Free the message after a time limit so it can be picked up again (2 min in design, 20s in testing) | Lease |
| Provider doesn't reply | Give up on this try after 10 seconds | Timeout |
| Same message sent again | Use the same ID on every retry, so the provider skips repeats (remembered for 24 hours) | Idempotency key |
| Message is no longer useful | Don't send it; mark it `expired` (reset: 30 min, sale: when it ends, confirmation: never) | Expiry |
| Failures go unnoticed | Email a report every day, even when the count is 0 (not scheduled yet) | Heartbeat |


## How to run 

Create a `.env` file containing `RESEND_API_KEY` and `REPORT_EMAIL`. Keep it in `.gitignore`.

```
python add_messages.py
python outbox.py          # normal worker
python outbox.py urgent   # in a second window: priority 1 only
```
