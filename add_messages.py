from outbox import connect, add

db = connect("outbox.db")
me = "aayushgupta7725@gmail.com"

add(db, me, "Order #501 confirmed", 1)
add(db, me, "Reset your password", 1, expires_in=30 * 60)
add(db, me, "50% off!", 2, expires_in=12 * 60 * 60)
print("added 3 messages")