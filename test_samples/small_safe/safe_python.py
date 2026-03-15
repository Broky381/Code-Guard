import sqlite3


def get_user_by_name(db_path: str, name: str):
    conn = sqlite3.connect(db_path)
    try:
        cur = conn.cursor()
        cur.execute("SELECT id, name FROM users WHERE name = ?", (name,))
        return cur.fetchall()
    finally:
        conn.close()


def render_text(text: str) -> str:
    # minimal HTML escape
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&#x27;")
    )

