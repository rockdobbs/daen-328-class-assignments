import os
from sqlalchemy import create_engine, text
from datetime import datetime as dt

print("Welcome! Let's add your quote to the PostgreSQL database.")
quote = input("Enter your favorite quote: ")
db_url = os.getenv("DATABASE_URL")
engine = create_engine(db_url)

with engine.connect() as conn:
  conn.execute(text("CREATE TABLE IF NOT EXISTS quotes (timestamp TIMESTAMPTZ PRIMARY KEY, message TEXT);"))
  conn.execute(text("INSERT INTO quotes (timestamp, message) VALUES (CURRENT_TIMESTAMP, :message);"), {"message": quote})
  conn.commit()
  result = conn.execute(text("SELECT * FROM quotes ORDER BY timestamp DESC;"))
  print("\nAll quotes in the PostgreSQL database:")
  for row in result:
    print(f"{row.timestamp}: {row.message}")