import tkinter as tk
from tkinter import ttk


class NewScanDialog(tk.Toplevel):
    """
    Dialog เลือกประเภทการสแกน
    - เลือก: โฟลเดอร์ (Project), ไฟล์เดียว, GitHub Repository
    - ตั้งค่า self.result เป็น 'dir' / 'file' / 'github' หรือ None ถ้ายกเลิก
    - ไม่มีตัวเลือกภาษา: สแกนทุกภาษาที่ Registry รองรับ (รวมนามสกุลใหม่เมื่อเพิ่มภาษาใน languages/)
    """

    def __init__(self, parent) -> None:
        super().__init__(parent)
        self.title("สแกนใหม่")
        self.result: str | None = None

        self.transient(parent)
        self.grab_set()

        main = ttk.Frame(self, padding=16)
        main.pack(fill="both", expand=True)

        ttk.Label(
            main,
            text="ต้องการสแกนแบบไหน?",
            font=("Helvetica", 12, "bold"),
        ).pack(anchor="w", pady=(0, 8))

        ttk.Label(
            main,
            text="เลือกแหล่งที่มาด้านล่าง:",
            font=("Helvetica", 9),
        ).pack(anchor="w", pady=(0, 12))

        btn_frame = ttk.Frame(main)
        btn_frame.pack(fill="x")

        ttk.Button(
            btn_frame,
            text="โฟลเดอร์ที่จะสแกน",
            command=lambda: self._choose("dir"),
            width=28,
        ).pack(fill="x", pady=(0, 0))
        ttk.Label(
            btn_frame,
            text="สแกนทั้งโฟลเดอร์ (เช่น repo/workspace)",
            font=("Helvetica", 8),
            foreground="gray",
        ).pack(anchor="w", padx=4, pady=(0, 6))

        ttk.Button(
            btn_frame,
            text="ไฟล์เดียว",
            command=lambda: self._choose("file"),
            width=28,
        ).pack(fill="x", pady=(0, 0))
        ttk.Label(
            btn_frame,
            text="สแกนไฟล์หรือสคริปต์เดียวอย่างรวดเร็ว",
            font=("Helvetica", 8),
            foreground="gray",
        ).pack(anchor="w", padx=4, pady=(0, 6))

        ttk.Button(
            btn_frame,
            text="Repository บน GitHub",
            command=lambda: self._choose("github"),
            width=28,
        ).pack(fill="x", pady=(0, 0))
        ttk.Label(
            btn_frame,
            text="โคลนและสแกน repository จาก GitHub",
            font=("Helvetica", 8),
            foreground="gray",
        ).pack(anchor="w", padx=4, pady=(0, 6))

        ttk.Button(
            main,
            text="ยกเลิก",
            command=self._cancel,
        ).pack(anchor="e", pady=(12, 0))

        self.update_idletasks()
        self.geometry(
            f"+{parent.winfo_rootx() + 80}+{parent.winfo_rooty() + 80}"
        )

        self.wait_window(self)

    def _choose(self, mode: str) -> None:
        self.result = mode.strip().lower()
        self.destroy()

    def _cancel(self) -> None:
        self.result = None
        self.destroy()
