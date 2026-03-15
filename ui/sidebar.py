import tkinter as tk
from tkinter import ttk


class Sidebar(ttk.Frame):
    """
    Sidebar สำหรับนำทางหลักของ CodeGuard (Dashboard / Projects / Scan Results / Vulnerabilities / Rules / Settings)
    แยกเป็น component เดียว ใช้ callback on_nav(view_key) เพื่อแจ้ง App ให้เปลี่ยนหน้า
    """

    MENU_ITEMS = [
        ("dashboard", "🏠  ภาพรวม"),
        ("projects", "📁  โปรเจกต์"),
        ("scan_results", "🔍  ผลการสแกน"),
        ("vulnerabilities", "⚠️  ช่องโหว่"),
        ("rules", "📋  กฎ (Rules)"),
        ("settings", "⚙️  ตั้งค่า"),
    ]

    def __init__(self, parent, on_nav) -> None:
        super().__init__(parent)
        self.on_nav = on_nav
        self.config(padding=(12, 16))

        self.active_key = None
        self.buttons = {}

        # Header / Logo
        header = ttk.Label(self, text="🛡 CodeGuard", font=("Helvetica", 16, "bold"))
        header.pack(anchor="w", pady=(0, 16))

        # เมนูหลัก
        for key, label in self.MENU_ITEMS:
            btn = ttk.Button(self, text=label, command=lambda k=key: self._on_click(k))
            btn.pack(fill="x", pady=2)
            self.buttons[key] = btn

        # Spacer + footer
        ttk.Label(self, text="", padding=(0, 8)).pack(fill="x", expand=True)
        self.footer = ttk.Label(self, text="DevSecOps • Blue Team", font=("Helvetica", 9))
        self.footer.pack(anchor="w", pady=(8, 0))

    def _on_click(self, key: str) -> None:
        if callable(self.on_nav):
            self.on_nav(key)

    def set_active(self, key: str) -> None:
        """
        อัปเดตสถานะปุ่ม active:
        - ปุ่มที่ active จะเป็นตัวหนา + disabled เพื่อกันคลิกซ้ำ
        - ปุ่มอื่น ๆ กลับเป็นปกติ
        """
        self.active_key = key
        for k, btn in self.buttons.items():
            if k == key:
                btn.configure(state=tk.DISABLED)
            else:
                btn.configure(state=tk.NORMAL)

