from outbox import connect

db = connect()
rows = db.execute("""
    SELECT id, recipient, message, attempts
    FROM outbox
    WHERE status = 'failed'
    ORDER BY priority, created_at
""").fetchall()

print(len(rows), "failed message(s)")
for row in rows:
    print(row)