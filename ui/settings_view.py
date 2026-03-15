"""
Settings View — ตั้งค่าทั่วไป และส่วนเพิ่มภาษา (ให้โปรแกรมรู้จักภาษาที่จะสแกน)
"""
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog

try:
    from language_registry import (
        get_languages_list,
        get_language_config,
        get_languages_dir,
        register_new_language,
        remove_language,
        has_languages_dir,
    )
except ImportError:
    get_languages_list = None
    get_language_config = None
    get_languages_dir = None
    register_new_language = None
    remove_language = None
    has_languages_dir = None


class AddLanguageDialog(tk.Toplevel):
    """Dialog เพิ่มภาษาใหม่: ชื่อ, รหัส, นามสกุลไฟล์ (เฉพาะ source code), ใช้ AST หรือไม่"""
    def __init__(self, parent) -> None:
        super().__init__(parent)
        self.title("เพิ่มภาษาใหม่")
        self.result = None  # dict or None
        self.transient(parent)
        self.grab_set()

        f = ttk.Frame(self, padding=16)
        f.pack(fill="both", expand=True)
        f.columnconfigure(1, weight=1)

        ttk.Label(f, text="ชื่อภาษา (แสดงในโปรแกรม):").grid(row=0, column=0, sticky="w", pady=2)
        self.name_var = tk.StringVar()
        ttk.Entry(f, textvariable=self.name_var, width=28).grid(row=0, column=1, sticky="ew", pady=2)

        ttk.Label(f, text="รหัสภาษา (ID, ภาษาอังกฤษ):").grid(row=1, column=0, sticky="w", pady=2)
        self.id_var = tk.StringVar()
        ttk.Entry(f, textvariable=self.id_var, width=28).grid(row=1, column=1, sticky="ew", pady=2)
        ttk.Label(f, text="เช่น c, go, rust (ใช้เป็นชื่อโฟลเดอร์)", font=("Helvetica", 8), foreground="gray").grid(row=2, column=1, sticky="w")

        ttk.Label(f, text="นามสกุลไฟล์ (เฉพาะ source code):").grid(row=3, column=0, sticky="w", pady=(8, 2))
        self.ext_var = tk.StringVar()
        ttk.Entry(f, textvariable=self.ext_var, width=28).grid(row=3, column=1, sticky="ew", pady=2)
        ttk.Label(f, text="คั่นด้วย comma เช่น .c, .h หรือ .go", font=("Helvetica", 8), foreground="gray").grid(row=4, column=1, sticky="w")

        self.use_ast_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(f, text="ใช้การวิเคราะห์ AST (ถ้ารองรับ)", variable=self.use_ast_var).grid(row=5, column=0, columnspan=2, sticky="w", pady=(8, 0))

        btn_f = ttk.Frame(f)
        btn_f.grid(row=6, column=0, columnspan=2, sticky="e", pady=(16, 0))
        ttk.Button(btn_f, text="บันทึก", command=self._save).pack(side="left", padx=4)
        ttk.Button(btn_f, text="ยกเลิก", command=self.destroy).pack(side="left")

        self.geometry(f"+{parent.winfo_rootx() + 100}+{parent.winfo_rooty() + 100}")
        self.wait_window(self)

    def _save(self) -> None:
        name = self.name_var.get() or ""
        lang_id = self.id_var.get() or ""
        ext_text = self.ext_var.get() or ""
        if not name.strip():
            messagebox.showwarning("ข้อมูลไม่ครบ", "กรุณาระบุชื่อภาษา", parent=self)
            return
        if not lang_id.strip():
            messagebox.showwarning("ข้อมูลไม่ครบ", "กรุณาระบุรหัสภาษา (ID)", parent=self)
            return
        if not ext_text.strip():
            messagebox.showwarning("ข้อมูลไม่ครบ", "กรุณาระบุนามสกุลไฟล์ (เช่น .c, .h)", parent=self)
            return
        extensions = [e.strip() for e in ext_text.split(",") if e.strip()]
        self.result = {
            "name": name.strip(),
            "lang_id": lang_id.strip(),
            "extensions": extensions,
            "use_ast": self.use_ast_var.get(),
        }
        self.destroy()


class SettingsView(ttk.Frame):
    """
    Settings — ตั้งค่าทั่วไป และส่วนให้ผู้ใช้เพิ่มภาษา (ลงทะเบียนนามสกุล source code)
    """

    def __init__(self, parent, *, on_languages_changed: callable = None) -> None:
        super().__init__(parent, padding=16)
        self.on_languages_changed = on_languages_changed
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)

        ttk.Label(
            self,
            text="ตั้งค่า",
            font=("Helvetica", 18, "bold"),
        ).grid(row=0, column=0, sticky="w")

        # ส่วนเพิ่มภาษา
        lang_frame = ttk.LabelFrame(self, text="ภาษาที่รองรับการสแกน", padding=12)
        lang_frame.grid(row=1, column=0, sticky="nsew", pady=(12, 0))
        lang_frame.columnconfigure(0, weight=1)

        ttk.Label(
            lang_frame,
            text="โปรแกรมจะสแกนเฉพาะไฟล์ที่มีนามสกุลตามที่กำหนดต่อภาษา คุณสามารถเพิ่มภาษาใหม่ได้ด้านล่าง (เฉพาะนามสกุลไฟล์ source code)",
            font=("Helvetica", 9),
            foreground="gray",
        ).grid(row=0, column=0, sticky="w", pady=(0, 8))

        self.lang_listbox = tk.Listbox(lang_frame, height=8, width=60)
        self.lang_listbox.grid(row=1, column=0, sticky="nsew", pady=(0, 8))
        lang_frame.rowconfigure(1, weight=1)

        btn_row = ttk.Frame(lang_frame)
        btn_row.grid(row=2, column=0, sticky="ew", pady=(0, 4))
        btn_row.columnconfigure(0, weight=1)
        ttk.Button(btn_row, text="เพิ่มภาษาใหม่...", command=self._add_language).pack(side="left", padx=(0, 8))
        ttk.Button(btn_row, text="ลบภาษาที่เลือก", command=self._remove_language).pack(side="left", padx=4)

        self._lang_ids: list[str] = []  # ลำดับตรงกับรายการใน listbox
        self._refresh_language_list()

    def _refresh_language_list(self) -> None:
        self.lang_listbox.delete(0, tk.END)
        self._lang_ids.clear()
        if not get_languages_list or not has_languages_dir or not has_languages_dir():
            self.lang_listbox.insert(tk.END, "(ยังไม่มีภาษาที่ลงทะเบียน — กด 'เพิ่มภาษาใหม่')")
            return
        try:
            for lang in get_languages_list():
                name = lang.get("name", lang["id"])
                lid = lang["id"]
                self._lang_ids.append(lid)
                cfg = get_language_config(lid) if get_language_config else None
                exts = cfg.get("extensions", []) if cfg else []
                ext_str = ", ".join(exts) if exts else "-"
                self.lang_listbox.insert(tk.END, f"{name} ({lid}) — นามสกุล: {ext_str}")
        except Exception:
            self.lang_listbox.insert(tk.END, "(โหลดรายการไม่ได้)")

    def _add_language(self) -> None:
        if not register_new_language:
            messagebox.showinfo(
                "ไม่พร้อมใช้งาน",
                "ระบบลงทะเบียนภาษาต้องใช้ language_registry",
                parent=self,
            )
            return
        dialog = AddLanguageDialog(self)
        if not dialog.result:
            return
        r = dialog.result
        ok, err = register_new_language(
            name=r["name"],
            lang_id=r["lang_id"],
            extensions=r["extensions"],
            use_ast=r["use_ast"],
        )
        if ok:
            self._refresh_language_list()
            if callable(self.on_languages_changed):
                self.on_languages_changed()
            messagebox.showinfo(
                "เพิ่มภาษาแล้ว",
                f"เพิ่มภาษา '{r['name']}' เรียบร้อยแล้ว โปรแกรมจะรู้จักนามสกุล: {', '.join(r['extensions'])}\n\nคุณสามารถเพิ่มกฎในหน้า Rules โดยเลือกโฟลเดอร์ \"languages / {r['name']}\"",
                parent=self,
            )
        else:
            messagebox.showerror("เพิ่มภาษาล้มเหลว", err or "เกิดข้อผิดพลาด", parent=self)

    def _remove_language(self) -> None:
        if not remove_language:
            messagebox.showinfo(
                "ไม่พร้อมใช้งาน",
                "ระบบลงทะเบียนภาษาต้องใช้ language_registry",
                parent=self,
            )
            return
        sel = self.lang_listbox.curselection()
        if not sel or not self._lang_ids:
            messagebox.showwarning(
                "ยังไม่ได้เลือก",
                "กรุณาเลือกภาษาที่ต้องการลบจากรายการด้านบน",
                parent=self,
            )
            return
        idx = int(sel[0])
        if idx < 0 or idx >= len(self._lang_ids):
            return
        lang_id = self._lang_ids[idx]
        display = self.lang_listbox.get(idx)
        if not messagebox.askyesno(
            "ยืนยันการลบภาษา",
            f"ต้องการลบภาษานี้หรือไม่?\n\n{display}\n\nโฟลเดอร์ languages/{lang_id}/ และไฟล์ config + rules ข้างในจะถูกลบทั้งหมด",
            parent=self,
        ):
            return
        ok, err = remove_language(lang_id)
        if ok:
            self._refresh_language_list()
            if callable(self.on_languages_changed):
                self.on_languages_changed()
            messagebox.showinfo("ลบภาษาแล้ว", f"ลบภาษา '{lang_id}' เรียบร้อยแล้ว", parent=self)
        else:
            messagebox.showerror("ลบภาษาล้มเหลว", err or "เกิดข้อผิดพลาด", parent=self)
