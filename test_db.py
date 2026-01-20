# test_db.py
from db import db_cursor

with db_cursor() as cur:
    cur.execute("SELECT now() AS server_time;")
    print("🕒 当前数据库时间：", cur.fetchone()["server_time"])
