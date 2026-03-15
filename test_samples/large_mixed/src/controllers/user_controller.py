from src.utils.strings import escape_html


def safe_profile(name: str) -> str:
    return f"<h1>{escape_html(name)}</h1>"


def vuln_profile(name: str) -> str:
    # Vulnerable XSS: no escaping
    return "<h1>" + name + "</h1>"

