"""
หน้ากฎ (Rules) — จัดการไฟล์ rule และกำหนด/แก้ไข rule ในพื้นที่เนื้อหาหลัก (ไม่เปิดหน้าต่างแยก)
- รองรับทั้งโฟลเดอร์ rules/ (และ rules_subdir) และโฟลเดอร์ languages/ (ต่อภาษา)
- รายการไฟล์ rule (YAML) + สถานะเปิด/ปิดใช้
- เลือกไฟล์แล้วแสดงตาราง rule + ปุ่ม เพิ่ม / แก้ไข / ลบ / สลับสถานะ / บันทึก
"""
import os
import shutil
import tkinter as tk
from tkinter import ttk, messagebox, filedialog, simpledialog

from scanner import RULES_DIR, load_rules, save_rules

try:
    from language_registry import (
        get_languages_list,
        get_rules_path_for_language,
        has_languages_dir,
        get_languages_dir,
    )
except ImportError:
    get_languages_list = None
    get_rules_path_for_language = None
    has_languages_dir = None
    get_languages_dir = None


class RuleDialog(tk.Toplevel):
    """ฟอร์มเพิ่ม/แก้ไข rule (id, severity, issue, pattern, description, recommendation)."""
    def __init__(self, parent, title: str, rule: dict | None = None) -> None:
        super().__init__(parent)
        self.title(title)
        self.result = None
        self.rule = rule or {}

        self.transient(parent)
        self.grab_set()

        mainframe = ttk.Frame(self, padding=12)
        mainframe.grid(row=0, column=0, sticky="nsew")
        mainframe.columnconfigure(1, weight=1)

        fields = ["id", "severity", "issue", "pattern"]
        self.entries = {}
        for i, field in enumerate(fields):
            lbl = field.capitalize() if field != "id" else "ID"
            ttk.Label(mainframe, text=lbl).grid(row=i, column=0, sticky="nw", pady=2)
            if field == "severity":
                self.entries[field] = ttk.Combobox(
                    mainframe, values=["High", "Medium", "Low"], width=28
                )
                self.entries[field].grid(row=i, column=1, sticky="ew", pady=2)
            else:
                self.entries[field] = ttk.Entry(mainframe, width=32)
                self.entries[field].grid(row=i, column=1, sticky="ew", pady=2)
            val = self.rule.get(field, "")
            if val:
                self.entries[field].insert(0, str(val))

        row = len(fields)
        ttk.Label(mainframe, text="Description").grid(row=row, column=0, sticky="nw", pady=2)
        self.entries["description"] = tk.Text(mainframe, height=2, width=32)
        self.entries["description"].grid(row=row, column=1, sticky="ew", pady=2)
        self.entries["description"].insert("1.0", self.rule.get("description", ""))
        row += 1
        ttk.Label(mainframe, text="Recommendation").grid(row=row, column=0, sticky="nw", pady=2)
        self.entries["recommendation"] = tk.Text(mainframe, height=2, width=32)
        self.entries["recommendation"].grid(row=row, column=1, sticky="ew", pady=2)
        self.entries["recommendation"].insert("1.0", self.rule.get("recommendation", ""))
        row += 1

        btn_frame = ttk.Frame(mainframe, padding=(0, 10, 0, 0))
        btn_frame.grid(row=row, column=0, columnspan=2, sticky="e")
        ttk.Button(btn_frame, text="บันทึก", command=self._on_save).pack(side="left", padx=4)
        ttk.Button(btn_frame, text="ยกเลิก", command=self.destroy).pack(side="left", padx=4)

        self.update_idletasks()
        self.geometry(f"+{parent.winfo_rootx() + 80}+{parent.winfo_rooty() + 80}")
        self.wait_window(self)

    def _on_save(self) -> None:
        self.result = {}
        for field, w in self.entries.items():
            if isinstance(w, tk.Text):
                self.result[field] = w.get("1.0", tk.END).strip()
            else:
                self.result[field] = (w.get() or "").strip()
        self.destroy()


class RulesView(ttk.Frame):
    """
    หน้ากฎ (Rules) ในพื้นที่เนื้อหาหลัก
    - ด้านบน: รายการไฟล์ rule (YAML) + สถานะ เปิด/ปิดใช้ + ปุ่มสลับสถานะ
    - ด้านล่าง: เมื่อเลือกไฟล์ → แสดงตาราง rule + ปุ่ม เพิ่ม / แก้ไข / ลบ / สลับสถานะ rule / บันทึก
    """

    def __init__(
        self,
        parent,
        *,
        get_config: callable,
        save_config: callable,
        on_reload_rules: callable,
    ) -> None:
        super().__init__(parent, padding=16)
        self.get_config = get_config
        self.save_config = save_config
        self.on_reload_rules = on_reload_rules
        # rules_dir หลัก และโฟลเดอร์ปัจจุบันที่กำลังดู
        self.base_rules_dir = RULES_DIR
        if not os.path.exists(self.base_rules_dir):
            os.makedirs(self.base_rules_dir)
        self.rules_dir = self.base_rules_dir  # โฟลเดอร์ที่ใช้แสดง/แก้ไขปัจจุบัน

        self._current_file: str | None = None
        self._regex_rules: list = []
        self._ast_rules: list = []

        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)

        # หัวข้อ
        ttk.Label(
            self,
            text="กฎ (Rules)",
            font=("Helvetica", 18, "bold"),
        ).grid(row=0, column=0, sticky="w")
        ttk.Label(
            self,
            text="จัดการไฟล์ rule และกำหนด/แก้ไขกฎการสแกน — เลือกไฟล์ด้านล่างแล้วเพิ่มหรือแก้ rule",
            font=("Helvetica", 10),
            foreground="gray",
        ).grid(row=1, column=0, sticky="w", pady=(2, 10))

        # พื้นที่หลัก: ซ้าย = รายการไฟล์, ขวา = ตาราง rule + ปุ่ม
        main_pane = ttk.Frame(self)
        main_pane.grid(row=2, column=0, sticky="nsew")
        main_pane.columnconfigure(1, weight=1)
        main_pane.rowconfigure(0, weight=1)

        # ซ้าย: รายการไฟล์ rule + ตัวเลือกโฟลเดอร์
        left_frame = ttk.LabelFrame(main_pane, text="ไฟล์ Rule", padding=8)
        left_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        left_frame.rowconfigure(3, weight=1)
        left_frame.columnconfigure(0, weight=1)

        folder_row = ttk.Frame(left_frame)
        folder_row.grid(row=0, column=0, sticky="ew", pady=(0, 4))
        ttk.Label(folder_row, text="โฟลเดอร์กฎ:").pack(side="left")
        self.folder_var = tk.StringVar()
        self.folder_combo = ttk.Combobox(
            folder_row,
            textvariable=self.folder_var,
            state="readonly",
            width=24,
        )
        self.folder_combo.pack(side="left", padx=(4, 0))
        self.folder_combo.bind("<<ComboboxSelected>>", self._on_folder_change)
        ttk.Button(
            folder_row,
            text="เพิ่มโฟลเดอร์...",
            command=self._add_rule_folder,
        ).pack(side="left", padx=(6, 0))
        ttk.Button(
            folder_row,
            text="ลบโฟลเดอร์...",
            command=self._delete_rule_folder,
        ).pack(side="left", padx=(4, 0))

        btn_row0 = ttk.Frame(left_frame)
        btn_row0.grid(row=1, column=0, sticky="ew", pady=(2, 6))
        left_frame.columnconfigure(0, weight=1)
        ttk.Button(btn_row0, text="นำเข้าไฟล์ rule", command=self._import_rule_file).pack(
            side="left", padx=(0, 4)
        )
        ttk.Button(btn_row0, text="สร้างไฟล์ rule ใหม่", command=self._new_rule_file).pack(
            side="left", padx=4
        )
        ttk.Button(left_frame, text="รีเฟรชรายการ", command=self._refresh_file_list).grid(
            row=2, column=0, sticky="ew", pady=(0, 6)
        )
        self.file_tree = ttk.Treeview(
            left_frame, columns=("file", "status"), show="headings", height=12
        )
        self.file_tree.heading("file", text="ไฟล์")
        self.file_tree.heading("status", text="สถานะ")
        self.file_tree.column("file", width=180)
        self.file_tree.column("status", width=72)
        self.file_tree.grid(row=3, column=0, sticky="nsew", pady=(0, 6))
        self.file_tree.bind("<<TreeviewSelect>>", self._on_file_select)
        self.file_tree.bind("<Double-1>", lambda e: self._on_file_select(e))
        self.file_tree.bind("<Button-3>", self._show_file_context_menu)
        vsb = ttk.Scrollbar(left_frame, orient="vertical", command=self.file_tree.yview)
        self.file_tree.configure(yscrollcommand=vsb.set)
        vsb.grid(row=3, column=1, sticky="ns", pady=(0, 6))

        ttk.Button(left_frame, text="สลับสถานะไฟล์", command=self._toggle_file_state).grid(
            row=4, column=0, sticky="ew", pady=(0, 4)
        )

        # ขวา: ตาราง rule + ปุ่ม (แสดงเมื่อเลือกไฟล์)
        right_frame = ttk.Frame(main_pane, padding=0)
        right_frame.grid(row=0, column=1, sticky="nsew")
        right_frame.columnconfigure(0, weight=1)
        right_frame.rowconfigure(1, weight=1)

        self.right_header = ttk.Label(
            right_frame,
            text="เลือกไฟล์ rule ทางซ้ายเพื่อดูและแก้ไขกฎ",
            font=("Helvetica", 11),
            foreground="gray",
        )
        self.right_header.grid(row=0, column=0, sticky="w", pady=(0, 6))

        self.rule_btns = ttk.Frame(right_frame)
        self.rule_btns.grid(row=0, column=0, sticky="ew", pady=(0, 4))
        self.rule_btns.columnconfigure(0, weight=1)
        ttk.Button(self.rule_btns, text="เพิ่ม rule...", command=self._add_rule).grid(
            row=0, column=0, sticky="w", padx=(0, 4)
        )
        ttk.Button(self.rule_btns, text="แก้ไข rule", command=self._edit_rule).grid(
            row=0, column=1, sticky="w", padx=4
        )
        ttk.Button(self.rule_btns, text="ลบ rule", command=self._delete_rule).grid(
            row=0, column=2, sticky="w", padx=4
        )
        ttk.Button(self.rule_btns, text="สลับสถานะ rule", command=self._toggle_rule_state).grid(
            row=0, column=3, sticky="w", padx=4
        )
        ttk.Button(self.rule_btns, text="บันทึก", command=self._save_rules).grid(
            row=0, column=4, sticky="e", padx=4
        )
        self.rule_btns.grid_remove()

        table_frame = ttk.Frame(right_frame)
        table_frame.grid(row=1, column=0, sticky="nsew")
        table_frame.columnconfigure(0, weight=1)
        table_frame.rowconfigure(0, weight=1)

        self.rule_tree = ttk.Treeview(
            table_frame,
            columns=("id", "severity", "issue", "pattern", "status"),
            show="headings",
        )
        self.rule_tree.heading("id", text="ID")
        self.rule_tree.heading("severity", text="ระดับ")
        self.rule_tree.heading("issue", text="Issue")
        self.rule_tree.heading("pattern", text="Pattern")
        self.rule_tree.heading("status", text="สถานะ")
        self.rule_tree.column("id", width=100)
        self.rule_tree.column("severity", width=72)
        self.rule_tree.column("issue", width=180)
        self.rule_tree.column("pattern", width=180)
        self.rule_tree.column("status", width=80)
        self.rule_tree.grid(row=0, column=0, sticky="nsew")
        rvsb = ttk.Scrollbar(table_frame, orient="vertical", command=self.rule_tree.yview)
        self.rule_tree.configure(yscrollcommand=rvsb.set)
        rvsb.grid(row=0, column=1, sticky="ns")
        self.rule_tree.tag_configure("disabled", foreground="gray")

        # เตรียมรายการโฟลเดอร์ + โหลดไฟล์ในโฟลเดอร์เริ่มต้น
        self._init_folder_options()
        self._refresh_file_list()

    def refresh_folder_options(self) -> None:
        """รีเฟรชรายการโฟลเดอร์ (ใช้เมื่อมีการเพิ่มภาษาจาก Settings)."""
        self._init_folder_options()
        self._refresh_file_list()

    def _refresh_file_list(self) -> None:
        for i in self.file_tree.get_children():
            self.file_tree.delete(i)
        if not os.path.isdir(self.rules_dir):
            return
        config = self.get_config()
        disabled = list(config.get("disabled_rule_files", []) or [])
        for f in sorted(os.listdir(self.rules_dir)):
            if not f.endswith(".yaml"):
                continue
            status = "ปิดใช้งาน" if f in disabled else "เปิดใช้งาน"
            tags = ("disabled",) if f in disabled else ()
            self.file_tree.insert("", "end", values=(f, status), tags=tags)

    def _init_folder_options(self) -> None:
        """เตรียมรายการโฟลเดอร์กฎ: rules/ (หลัก + subfolder) และ languages/ (ต่อภาษา) ถ้ามี."""
        options: list[tuple[str, str]] = []
        # โฟลเดอร์หลัก rules/
        options.append(("rules (หลัก)", self.base_rules_dir))
        # subdirectories ภายใต้ rules/
        try:
            for name in sorted(os.listdir(self.base_rules_dir)):
                path = os.path.join(self.base_rules_dir, name)
                if os.path.isdir(path):
                    options.append((f"rules/{name}", path))
        except OSError:
            pass
        # โฟลเดอร์ languages/ (ต่อภาษา) — ใช้ตอนสแกนเมื่อมี Plugin-based
        if has_languages_dir and has_languages_dir() and get_languages_list and get_rules_path_for_language:
            try:
                for lang in get_languages_list():
                    path = get_rules_path_for_language(lang["id"])
                    if path and os.path.isfile(path):
                        dir_path = os.path.dirname(path)
                        options.append((f"languages / {lang.get('name', lang['id'])}", dir_path))
            except Exception:
                pass

        self._folder_options = options
        labels = [label for label, _ in options]

        # เลือกโฟลเดอร์เริ่มต้นตาม config.rules_subdir ถ้ามี ไม่เช่นนั้นใช้ค่าปัจจุบัน/ค่าแรก
        config = self.get_config()
        desired_path = None
        rules_subdir = (config.get("rules_subdir") or "").strip()
        if rules_subdir:
            candidate = os.path.join(self.base_rules_dir, rules_subdir)
            if os.path.isdir(candidate):
                desired_path = os.path.abspath(candidate)

        current_label = self.folder_var.get()
        if labels:
            if not current_label or current_label not in labels:
                chosen_label = None
                if desired_path:
                    for label, path in options:
                        if os.path.abspath(path) == os.path.abspath(desired_path):
                            chosen_label = label
                            break
                if not chosen_label:
                    chosen_label = labels[0]
                self.folder_var.set(chosen_label)

        self.folder_combo["values"] = labels

        # sync rules_dir ตามโฟลเดอร์ที่เลือก
        current_label = self.folder_var.get()
        for label, path in options:
            if label == current_label:
                self.rules_dir = path
                break
        else:
            self.rules_dir = self.base_rules_dir

    def _on_folder_change(self, event) -> None:
        """เปลี่ยนโฟลเดอร์ rules ที่ใช้แสดง/แก้ไขผ่าน dropdown."""
        label = self.folder_var.get()
        for opt_label, path in getattr(self, "_folder_options", []):
            if opt_label == label:
                self.rules_dir = path
                break

        config = self.get_config()
        # ถ้าเลือกโฟลเดอร์ใต้ languages/ ไม่ต้องตั้ง rules_subdir (สแกนโหลดจาก languages/ อัตโนมัติ)
        languages_dir = get_languages_dir() if get_languages_dir else None
        is_under_languages = (
            languages_dir
            and os.path.commonpath([os.path.abspath(self.rules_dir), os.path.abspath(languages_dir)]) == os.path.abspath(languages_dir)
        )
        if not is_under_languages:
            # โฟลเดอร์ใต้ rules/ — บันทึก rules_subdir เพื่อ fallback เมื่อไม่มี languages/
            if os.path.abspath(self.rules_dir) == os.path.abspath(self.base_rules_dir):
                if "rules_subdir" in config:
                    del config["rules_subdir"]
            else:
                try:
                    rel = os.path.relpath(self.rules_dir, self.base_rules_dir)
                    if rel == ".":
                        if "rules_subdir" in config:
                            del config["rules_subdir"]
                    else:
                        config["rules_subdir"] = rel.replace("\\", "/")
                except ValueError:
                    pass
            self.save_config(config)
        # ให้ app reload rules เสมอ (โหลดจาก languages/ หรือ rules/ ตามที่ scanner กำหนด)
        self.on_reload_rules(config)

        self._clear_rule_editor()
        self._refresh_file_list()

    def _add_rule_folder(self) -> None:
        """เพิ่มโฟลเดอร์กฎโดยการ 'ดึงโฟลเดอร์จากที่อื่น' เข้ามาใต้ rules/ เพื่อให้ผู้ใช้เลือกได้ง่าย."""
        src_dir = filedialog.askdirectory(
            title="เลือกโฟลเดอร์ที่มีไฟล์ rule (.yaml)",
            mustexist=True,
        )
        if not src_dir:
            return
        src_dir = src_dir.strip()
        if not src_dir or not os.path.isdir(src_dir):
            return

        folder_name = os.path.basename(src_dir.rstrip("/\\")) or "imported_rules"
        dest_root = os.path.join(self.base_rules_dir, folder_name)

        # ถ้ามีอยู่แล้วและเป็นไฟล์ -> error, ถ้าเป็นโฟลเดอร์เดิมให้ merge ไฟล์เข้าไป
        if os.path.exists(dest_root) and not os.path.isdir(dest_root):
            messagebox.showerror(
                "เพิ่มโฟลเดอร์ไม่ได้",
                f"มีไฟล์ชื่อ '{folder_name}' อยู่แล้วใน rules/",
                parent=self,
            )
            return
        try:
            os.makedirs(dest_root, exist_ok=True)
        except OSError as e:
            messagebox.showerror(
                "เพิ่มโฟลเดอร์ไม่ได้",
                f"ไม่สามารถสร้างโฟลเดอร์ได้:\n{e}",
                parent=self,
            )
            return

        # คัดลอกเฉพาะไฟล์ .yaml ชั้นบนสุดจากโฟลเดอร์ที่เลือกเข้ามาไว้ใต้ rules/<folder_name>/
        copied_any = False
        try:
            for entry in os.listdir(src_dir):
                src_path = os.path.join(src_dir, entry)
                if os.path.isfile(src_path) and entry.lower().endswith(".yaml"):
                    dst_path = os.path.join(dest_root, entry)
                    shutil.copy2(src_path, dst_path)
                    copied_any = True
        except OSError as e:
            messagebox.showerror(
                "เพิ่มโฟลเดอร์ไม่ได้",
                f"เกิดข้อผิดพลาดระหว่างคัดลอกไฟล์:\n{e}",
                parent=self,
            )
            return

        if not copied_any:
            messagebox.showwarning(
                "ไม่พบไฟล์ rule",
                "โฟลเดอร์ที่เลือกไม่มีไฟล์ .yaml จึงไม่ได้คัดลอกไฟล์ใดเข้ามา",
                parent=self,
            )

        # รีโหลดตัวเลือกโฟลเดอร์และเลือกโฟลเดอร์ที่เพิ่งเพิ่ม
        self._init_folder_options()
        for label, p in getattr(self, "_folder_options", []):
            if p == dest_root:
                self.folder_var.set(label)
                break
        self._on_folder_change(None)

    def _delete_rule_folder(self) -> None:
        """ลบโฟลเดอร์กฎ (subfolder ใต้ rules/) ที่เลือกอยู่พร้อมไฟล์ข้างในทั้งหมด."""
        label = self.folder_var.get()
        target_path = None
        for opt_label, path in getattr(self, "_folder_options", []):
            if opt_label == label:
                target_path = path
                break
        if not target_path:
            return
        # ไม่อนุญาตให้ลบโฟลเดอร์หลัก rules/
        if os.path.abspath(target_path) == os.path.abspath(self.base_rules_dir):
            messagebox.showwarning(
                "ลบโฟลเดอร์ไม่ได้",
                "ไม่อนุญาตให้ลบโฟลเดอร์หลัก 'rules/'",
                parent=self,
            )
            return
        # ไม่อนุญาตให้ลบโฟลเดอร์ภายใต้ languages/ (เป็นโฟลเดอร์ภาษาของ Plugin-based)
        languages_dir = get_languages_dir() if get_languages_dir else None
        if languages_dir and os.path.isdir(languages_dir):
            try:
                if os.path.commonpath([os.path.abspath(target_path), os.path.abspath(languages_dir)]) == os.path.abspath(languages_dir):
                    messagebox.showwarning(
                        "ลบโฟลเดอร์ไม่ได้",
                        "โฟลเดอร์ภายใต้ languages/ ใช้สำหรับ Plugin-based ไม่สามารถลบจากที่นี่ได้\nถ้าต้องการลบภาษา ให้ลบโฟลเดอร์นั้นด้วยตนเอง",
                        parent=self,
                    )
                    return
            except ValueError:
                pass
        if not os.path.isdir(target_path):
            return
        if not messagebox.askyesno(
            "ยืนยันการลบโฟลเดอร์",
            f"ต้องการลบโฟลเดอร์กฎนี้พร้อมไฟล์ข้างในทั้งหมดหรือไม่?\n\n{target_path}",
            parent=self,
        ):
            return
        try:
            shutil.rmtree(target_path)
        except OSError as e:
            messagebox.showerror(
                "ลบโฟลเดอร์ไม่ได้",
                f"เกิดข้อผิดพลาดระหว่างลบโฟลเดอร์:\n{e}",
                parent=self,
            )
            return
        # เคลียร์ editor ถ้าเคยเปิดไฟล์จากโฟลเดอร์นี้
        self._clear_rule_editor()
        # รีโหลดตัวเลือกโฟลเดอร์และกลับไปที่ rules (หลัก)
        self._init_folder_options()
        for opt_label, path in getattr(self, "_folder_options", []):
            if os.path.abspath(path) == os.path.abspath(self.base_rules_dir):
                self.folder_var.set(opt_label)
                break
        self._on_folder_change(None)

    def _import_rule_file(self) -> None:
        """นำเข้าไฟล์ rule (.yaml) จากที่อื่น มาไว้ในโฟลเดอร์ rules ของโปรเจกต์"""
        path = filedialog.askopenfilename(
            title="เลือกไฟล์ rule ที่ต้องการนำเข้า",
            filetypes=[("YAML", "*.yaml"), ("All files", "*.*")],
        )
        if not path or not os.path.isfile(path):
            return
        name = os.path.basename(path)
        if not name.lower().endswith(".yaml"):
            name = name + ".yaml"
        dest = os.path.join(self.rules_dir, name)
        if os.path.exists(dest):
            if not messagebox.askyesno(
                "ไฟล์มีอยู่แล้ว",
                f'มีไฟล์ "{name}" อยู่แล้ว ต้องการแทนที่หรือไม่?',
                parent=self,
            ):
                return
        try:
            shutil.copy2(path, dest)
            self._refresh_file_list()
            self.on_reload_rules()
            messagebox.showinfo(
                "นำเข้าแล้ว",
                f'นำเข้าไฟล์ "{name}" เรียบร้อยแล้ว และโหลด rules ใหม่แล้ว',
                parent=self,
            )
        except OSError as e:
            messagebox.showerror(
                "นำเข้าล้มเหลว",
                f"ไม่สามารถคัดลอกไฟล์ได้:\n{e}",
                parent=self,
            )

    def _show_file_context_menu(self, event) -> None:
        """แสดงเมนูคลิกขวาที่รายการไฟล์ rule (ลบไฟล์)."""
        item = self.file_tree.identify_row(event.y)
        if item:
            self.file_tree.selection_set(item)
        menu = tk.Menu(self, tearoff=0)
        menu.add_command(label="ลบไฟล์ rule", command=self._delete_rule_file)
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    def _delete_rule_file(self) -> None:
        """ลบไฟล์ rule ที่เลือกจากดิสก์ (ยืนยันก่อน)."""
        sel = self.file_tree.selection()
        if not sel:
            messagebox.showwarning(
                "ยังไม่ได้เลือก",
                "กรุณาเลือกไฟล์ rule ที่ต้องการลบ (หรือคลิกขวาที่แถว)",
                parent=self,
            )
            return
        item = self.file_tree.item(sel[0])
        file_name = (item.get("values") or [""])[0]
        if not file_name:
            return
        if not messagebox.askyesno(
            "ยืนยันการลบไฟล์",
            f'ต้องการลบไฟล์ rule "{file_name}" จริงหรือไม่?\n\nไฟล์จะถูกลบออกจากดิสก์และไม่สามารถกู้คืนได้',
            parent=self,
        ):
            return
        path = os.path.join(self.rules_dir, file_name)
        if not os.path.isfile(path):
            self._refresh_file_list()
            return
        try:
            os.remove(path)
        except OSError as e:
            messagebox.showerror(
                "ลบล้มเหลว",
                f"ไม่สามารถลบไฟล์ได้:\n{e}",
                parent=self,
            )
            return
        if self._current_file == path:
            self._clear_rule_editor()
        config = self.get_config()
        disabled = list(config.get("disabled_rule_files", []) or [])
        if file_name in disabled:
            disabled.remove(file_name)
            config["disabled_rule_files"] = disabled
            self.save_config(config)
        self._refresh_file_list()
        self.on_reload_rules()
        messagebox.showinfo(
            "ลบแล้ว",
            f'ลบไฟล์ "{file_name}" เรียบร้อยแล้ว',
            parent=self,
        )

    def _new_rule_file(self) -> None:
        """สร้างไฟล์ rule ใหม่ (ว่าง) ในโฟลเดอร์ rules"""
        name = simpledialog.askstring(
            "สร้างไฟล์ rule ใหม่",
            "ชื่อไฟล์ (ลงท้าย .yaml):",
            initialvalue="custom_rules.yaml",
            parent=self,
        )
        if not name or not name.strip():
            return
        name = name.strip()
        if not name.lower().endswith(".yaml"):
            name = name + ".yaml"
        dest = os.path.join(self.rules_dir, name)
        if os.path.exists(dest):
            messagebox.showwarning(
                "มีไฟล์อยู่แล้ว",
                f'มีไฟล์ "{name}" อยู่แล้ว กรุณาใช้ชื่ออื่นหรือนำเข้าไฟล์แทน',
                parent=self,
            )
            return
        try:
            save_rules([], [], dest)
            self._refresh_file_list()
            self.on_reload_rules()
            messagebox.showinfo(
                "สร้างแล้ว",
                f'สร้างไฟล์ "{name}" เรียบร้อยแล้ว เลือกไฟล์นี้แล้วกด "เพิ่ม rule..." เพื่อเพิ่มกฎ',
                parent=self,
            )
        except OSError as e:
            messagebox.showerror(
                "สร้างล้มเหลว",
                f"ไม่สามารถสร้างไฟล์ได้:\n{e}",
                parent=self,
            )

    def _on_file_select(self, event) -> None:
        sel = self.file_tree.selection()
        if not sel:
            self._clear_rule_editor()
            return
        item = self.file_tree.item(sel[0])
        vals = item.get("values") or []
        if not vals:
            return
        file_name = vals[0]
        path = os.path.join(self.rules_dir, file_name)
        if not os.path.isfile(path):
            return
        self._current_file = path
        self._regex_rules, self._ast_rules = load_rules(path)
        self.right_header.config(text=f"กฎในไฟล์: {file_name}")
        self.rule_btns.grid()
        self._populate_rule_tree()

    def _clear_rule_editor(self) -> None:
        self._current_file = None
        self._regex_rules = []
        self._ast_rules = []
        self.right_header.config(text="เลือกไฟล์ rule ทางซ้ายเพื่อดูและแก้ไขกฎ")
        self.rule_btns.grid_remove()
        for i in self.rule_tree.get_children():
            self.rule_tree.delete(i)

    def _populate_rule_tree(self) -> None:
        for i in self.rule_tree.get_children():
            self.rule_tree.delete(i)
        all_rules = self._regex_rules + self._ast_rules
        for idx, rule in enumerate(all_rules):
            status = "ปิดใช้งาน" if rule.get("disabled") else "เปิดใช้งาน"
            pattern = rule.get("pattern", "") or "(AST)"
            if len(pattern) > 40:
                pattern = pattern[:37] + "..."
            self.rule_tree.insert(
                "",
                "end",
                iid=str(idx),
                values=(
                    rule.get("id", ""),
                    rule.get("severity", ""),
                    (rule.get("issue", "") or "")[:50],
                    pattern,
                    status,
                ),
                tags=("disabled",) if rule.get("disabled") else (),
            )

    def _toggle_file_state(self) -> None:
        sel = self.file_tree.selection()
        if not sel:
            messagebox.showwarning(
                "ยังไม่ได้เลือก",
                "กรุณาเลือกไฟล์ rule ที่ต้องการสลับสถานะ",
                parent=self,
            )
            return
        item = self.file_tree.item(sel[0])
        file_name = (item.get("values") or [""])[0]
        config = self.get_config()
        disabled = list(config.get("disabled_rule_files", []) or [])
        if file_name in disabled:
            disabled.remove(file_name)
        else:
            disabled.append(file_name)
        config["disabled_rule_files"] = disabled
        self.save_config(config)
        self.on_reload_rules(config)
        self._refresh_file_list()
        messagebox.showinfo(
            "อัปเดตแล้ว",
            "อัปเดตสถานะไฟล์ rule และโหลด rules ใหม่แล้ว",
            parent=self,
        )

    def _add_rule(self) -> None:
        if not self._current_file:
            return
        dialog = RuleDialog(self, title="เพิ่ม rule ใหม่", rule={})
        if not dialog.result:
            return
        new_rule = dialog.result
        if new_rule.get("pattern"):
            self._regex_rules.append(new_rule)
        else:
            self._ast_rules.append(new_rule)
        self._populate_rule_tree()

    def _edit_rule(self) -> None:
        if not self._current_file:
            return
        sel = self.rule_tree.selection()
        if not sel:
            messagebox.showwarning(
                "ยังไม่ได้เลือก",
                "กรุณาเลือก rule ที่ต้องการแก้ไข",
                parent=self,
            )
            return
        idx = int(sel[0])
        all_rules = self._regex_rules + self._ast_rules
        if idx < 0 or idx >= len(all_rules):
            return
        dialog = RuleDialog(self, title="แก้ไข rule", rule=all_rules[idx])
        if not dialog.result:
            return
        updated = dialog.result
        if updated.get("pattern"):
            for i, r in enumerate(self._regex_rules):
                if r.get("id") == updated.get("id"):
                    self._regex_rules[i] = updated
                    break
        else:
            for i, r in enumerate(self._ast_rules):
                if r.get("id") == updated.get("id"):
                    self._ast_rules[i] = updated
                    break
        self._populate_rule_tree()

    def _delete_rule(self) -> None:
        if not self._current_file:
            return
        sel = self.rule_tree.selection()
        if not sel:
            messagebox.showwarning(
                "ยังไม่ได้เลือก",
                "กรุณาเลือก rule ที่ต้องการลบ",
                parent=self,
            )
            return
        if not messagebox.askyesno(
            "ยืนยันการลบ",
            "ต้องการลบ rule นี้จริงหรือไม่?",
            parent=self,
        ):
            return
        idx = int(sel[0])
        all_rules = self._regex_rules + self._ast_rules
        if 0 <= idx < len(all_rules):
            deleted = all_rules[idx]
            if deleted in self._regex_rules:
                self._regex_rules.remove(deleted)
            elif deleted in self._ast_rules:
                self._ast_rules.remove(deleted)
        self._populate_rule_tree()

    def _toggle_rule_state(self) -> None:
        if not self._current_file:
            return
        for item_id in self.rule_tree.selection():
            try:
                idx = int(item_id)
            except ValueError:
                continue
            all_rules = self._regex_rules + self._ast_rules
            if 0 <= idx < len(all_rules):
                all_rules[idx]["disabled"] = not all_rules[idx].get("disabled", False)
        self._populate_rule_tree()

    def _save_rules(self) -> None:
        if not self._current_file:
            return
        save_rules(self._regex_rules, self._ast_rules, self._current_file)
        self.on_reload_rules()
        messagebox.showinfo(
            "บันทึกแล้ว",
            "บันทึก rules เรียบร้อยแล้ว และโหลดกฎใหม่แล้ว",
            parent=self,
        )
