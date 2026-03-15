import os
import sqlite3


def vuln_sql_injection(db_path: str):
    name = input("name: ")
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    # Vulnerable: string concatenation into SQL
    cur.execute("SELECT id, name FROM users WHERE name = '" + name + "'")
    return cur.fetchall()


def vuln_cmd_injection():
    user = input("who: ")
    # Vulnerable: command injection
    return os.popen("echo hello " + user).read()


API_KEY = "sk_test_1234567890"  # Vulnerable: hard-coded secret

