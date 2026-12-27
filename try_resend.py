import os
import resend

resend.api_key = os.environ["RESEND_API_KEY"]

params = {
    "from": "onboarding@resend.dev",
    "to": ["aayushgupta7725@gmail.com"],
    "subject": "Order confirmed",
    "text": "Your order #501 is confirmed.",
}
options = {"idempotency_key": "test-order/501"}

print(resend.Emails.send(params, options))
print(resend.Emails.send(params, options))   # same key again