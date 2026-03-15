# ui/theme.py — สีตามธีม (Dark ให้ตัวอักษรอ่านง่าย)

try:
    import sv_ttk
    def _current_theme():
        return getattr(sv_ttk, "get_theme", lambda: "dark")()
except Exception:
    def _current_theme():
        return "dark"

THEME_COLORS = {
    "light": {
        "text_fg": "#1a1a1a",
        "text_fg_dim": "#555555",
        "card_bg": "#ffffff",
        "severity_high": "red",
        "severity_medium": "orange",
        "severity_low": "#26a69a",
        "severity_safe": "green",
        "treeview_selected": "#b3d9ff",
        "code_linenum_bg": "#f0f0f0",
        "code_linenum_fg": "#333333",
        "code_bg": "#ffffff",
        "code_fg": "#000000",
        "code_highlight_bg": "#FFDDDD",
        "summary_bg": "#ffffff",
    },
    "dark": {
        "text_fg": "#e8e8e8",
        "text_fg_dim": "#b0b0b0",
        "card_bg": "#2d2d2d",
        "severity_high": "#ef9a9a",
        "severity_medium": "#ffcc80",
        "severity_low": "#80cbc4",
        "severity_safe": "#a5d6a7",
        "treeview_selected": "#2d4a6f",
        "code_linenum_bg": "#2d2d2d",
        "code_linenum_fg": "#b0b0b0",
        "code_bg": "#1e1e1e",
        "code_fg": "#d4d4d4",
        "code_highlight_bg": "#5c2d2d",
        "summary_bg": "#2d2d2d",
    },
}


def get_theme_colors():
    theme = _current_theme()
    return THEME_COLORS.get(theme, THEME_COLORS["dark"]).copy()
