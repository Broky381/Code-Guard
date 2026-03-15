import sqlite3


def safe_query(db_path: str, user_id: str):
    conn = sqlite3.connect(db_path)
    try:
        cur = conn.cursor()
        cur.execute("SELECT id, email FROM users WHERE id = ?", (user_id,))
        return cur.fetchall()
    finally:
        conn.close()


def vuln_query(db_path: str, email: str):
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()
    # Vulnerable: SQL injection via concatenation
    cur.execute("SELECT id FROM users WHERE email = '" + email + "'")
    return cur.fetchall()

