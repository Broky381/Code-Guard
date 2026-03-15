from tkinter import ttk, messagebox

from history_manager import list_scans, load_scan, delete_scan
from scanner import calculate_risk_score


class ProjectsView(ttk.Frame):
    """
    Projects View
    - ย้าย logic Scan History จาก ProjectView เดิมมาไว้ที่นี่
    - แสดงรายการผลสแกนจาก history_manager.list_scans()
    - เมื่อเลือกแถวจะเปิดผลสแกนใน ScanResultsView ผ่าน callback on_open_scan
    - ปุ่ม New Scan / Re-scan ใช้ callback จาก App
    """

    def __init__(self, parent, on_open_scan, on_new_scan=None, on_rescan=None, on_history_changed=None) -> None:
        super().__init__(parent, padding=16)
        self.on_open_scan = on_open_scan
        self.on_new_scan = on_new_scan
        self.on_rescan = on_rescan
        self.on_history_changed = on_history_changed

        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)

        header = ttk.Label(self, text="โปรเจกต์ / ประวัติการสแกน", font=("Helvetica", 18, "bold"))
        header.grid(row=0, column=0, sticky="w")

        toolbar = ttk.Frame(self)
        toolbar.grid(row=1, column=0, sticky="ew", pady=(8, 8))
        toolbar.columnconfigure(0, weight=1)

        ttk.Label(toolbar, text="ค้นหา (ชื่อโปรเจกต์):").grid(row=0, column=0, sticky="w")
        self.search_entry = ttk.Entry(toolbar, width=30)
        self.search_entry.grid(row=0, column=1, sticky="w", padx=(4, 16))
        # พิมพ์แล้ว filter ทันที (2.1)
        self.search_entry.bind("<KeyRelease>", lambda e: self.refresh_list())

        # ข้อความ hint / แสดงโปรเจกต์ที่เลือก (2.2 + 2.3)
        self.info_label = ttk.Label(
            toolbar,
            text="ดับเบิลคลิกแถวเพื่อเปิดผลสแกน",
            font=("Helvetica", 9),
            foreground="gray",
        )
        self.info_label.grid(row=1, column=0, columnspan=4, sticky="w", pady=(4, 0))

        table_frame = ttk.Frame(self)
        table_frame.grid(row=2, column=0, sticky="nsew")
        table_frame.rowconfigure(0, weight=1)
        table_frame.columnconfigure(0, weight=1)

        columns = ("project", "timestamp", "summary")
        # ใช้ selectmode='extended' เพื่อให้เลือกหลายแถวได้ (เหมือนติ๊กหลายรายการ)
        self.tree = ttk.Treeview(table_frame, columns=columns, show="headings", selectmode="extended")
        self.tree.heading("project", text="ชื่อโปรเจกต์")
        self.tree.heading("timestamp", text="สแกนล่าสุด")
        self.tree.heading("summary", text="สรุป")
        self.tree.column("project", width=220, anchor="w")
        self.tree.column("timestamp", width=150, anchor="center")
        self.tree.column("summary", width=180, anchor="w")
        self.tree.grid(row=0, column=0, sticky="nsew")

        # empty state / search ไม่เจอ (2.4)
        self.empty_label = ttk.Label(
            table_frame,
            text="",
            font=("Helvetica", 10),
            foreground="gray",
            anchor="center",
            justify="center",
        )
        self.empty_label.grid(row=1, column=0, sticky="nsew", pady=10)
        self.empty_label.grid_remove()

        # คลิกครั้งเดียว: แค่เลือก / ปรับสถานะปุ่ม
        self.tree.bind("<<TreeviewSelect>>", self._on_select)
        # ดับเบิลคลิก: เปิดผลสแกนของโปรเจ็กต์นั้น
        self.tree.bind("<Double-1>", self._on_double_click)

        btn_frame = ttk.Frame(self)
        btn_frame.grid(row=3, column=0, sticky="ew", pady=(8, 0))
        btn_frame.columnconfigure(0, weight=1)
        btn_frame.columnconfigure(1, weight=0)
        btn_frame.columnconfigure(2, weight=0)
        btn_frame.columnconfigure(3, weight=0)

        self.new_scan_btn = ttk.Button(
            btn_frame,
            text="สแกนใหม่...",
            command=self._new_scan,
        )
        self.new_scan_btn.grid(row=0, column=0, sticky="w")

        self.rescan_btn = ttk.Button(
            btn_frame,
            text="สแกนซ้ำที่เลือก",
            command=self._rescan_selected,
            state="disabled",
        )
        self.rescan_btn.grid(row=0, column=1, sticky="w", padx=(8, 0))

        self.delete_btn = ttk.Button(
            btn_frame,
            text="ลบที่เลือก",
            command=self._delete_selected,
            state="disabled",
        )
        self.delete_btn.grid(row=0, column=2, sticky="e")

        self.select_all_btn = ttk.Button(
            btn_frame,
            text="เลือกทั้งหมด",
            command=self._select_all,
        )
        self.select_all_btn.grid(row=0, column=3, sticky="e", padx=(8, 0))

        self.refresh_list()

    def refresh_list(self) -> None:
        """โหลดรายการสแกนจาก history_manager.list_scans() แล้วเติมลงตาราง + รองรับ search/empty state."""
        query = (self.search_entry.get() or "").strip().lower()

        for i in self.tree.get_children():
            self.tree.delete(i)

        scans = list_scans()
        has_any_visible = False

        for scan in scans:
            project_name = scan["project_name"]
            if query and query not in project_name.lower():
                continue

            data = load_scan(scan["id"])
            if data:
                results = data.get("results", [])
                score = data.get("security_score")
                if score is None:
                    score = calculate_risk_score(results)
                summary = (
                    f"{len(results)} issues, {score}/100" if results else "Safe"
                )
            else:
                summary = "—"
            self.tree.insert(
                "",
                "end",
                values=(project_name, scan["timestamp"], summary),
                iid=scan["id"],
            )
            has_any_visible = True

        # Empty / search state (2.4)
        if not scans and not query:
            self.empty_label.config(
                text="ยังไม่มีผลสแกน – กด 'สแกนใหม่...' เพื่อเริ่ม"
            )
            self.empty_label.grid()
        elif not has_any_visible:
            self.empty_label.config(
                text="ไม่พบผลลัพธ์ที่ตรงกับการค้นหา"
            )
            self.empty_label.grid()
        else:
            self.empty_label.grid_remove()

    # ------------------------------------------------------------------ events / actions
    def _on_select(self, event) -> None:
        selected = self.tree.selection()
        has_selection = bool(selected)
        self.delete_btn.config(state="normal" if has_selection else "disabled")
        self.rescan_btn.config(state="normal" if has_selection else "disabled")

        # อัปเดตข้อความ info ให้รู้ว่ามีเลือกกี่รายการ + ตัวอย่างโปรเจกต์แรก
        if has_selection:
            if len(selected) == 1:
                scan_id = selected[0]
                values = self.tree.item(scan_id)["values"]
                project_name = values[0] if values else ""
                self.info_label.config(
                    text=f"เลือก: {project_name} – ดับเบิลคลิกเพื่อเปิดผลสแกน (Ctrl/Shift เพื่อเลือกหลายรายการ)"
                )
            else:
                self.info_label.config(
                    text=f"เลือก {len(selected)} รายการ – ปุ่ม 'สแกนซ้ำที่เลือก' จะสแกนซ้ำทุกโปรเจกต์ที่เลือก"
                )
        else:
            self.info_label.config(
                text="ดับเบิลคลิกแถวเพื่อเปิดผลสแกน (Ctrl/Shift เพื่อเลือกหลายรายการ)"
            )

    def _on_double_click(self, event) -> None:
        """ดับเบิลคลิกที่แถวเพื่อเปิดผลสแกนของโปรเจ็กต์นั้นใน ScanResultsView."""
        if not self.tree.selection():
            return
        scan_id = self.tree.selection()[0]
        data = load_scan(scan_id)
        if self.on_open_scan and data is not None:
            self.on_open_scan(data)

    def _new_scan(self) -> None:
        """เรียก callback จาก App เพื่อเริ่มสแกนโปรเจกต์ใหม่."""
        if self.on_new_scan:
            self.on_new_scan()

    def _rescan_selected(self) -> None:
        """เรียก callback จาก App เพื่อ Re-scan จาก history ที่เลือก (รองรับหลายรายการ)."""
        selected = self.tree.selection()
        if not selected:
            return messagebox.showwarning(
                "ยังไม่ได้เลือก",
                "กรุณาเลือกผลสแกนที่ต้องการสแกนซ้ำ",
            )
        if len(selected) > 1:
            if not messagebox.askyesno(
                "ยืนยันการสแกนซ้ำหลายรายการ",
                f"ต้องการสแกนซ้ำ {len(selected)} รายการที่เลือกหรือไม่?",
            ):
                return
        if self.on_rescan:
            for scan_id in selected:
                self.on_rescan(scan_id)

    def _delete_selected(self) -> None:
        selected = self.tree.selection()
        if not selected:
            return messagebox.showwarning(
                "ยังไม่ได้เลือก",
                "กรุณาเลือกผลสแกนที่ต้องการลบ",
            )

        if len(selected) == 1:
            scan_id = selected[0]
            name = self.tree.item(scan_id)["values"][0]
            msg = f"ลบประวัติการสแกนของ \"{name}\"?\n\nการดำเนินการนี้ไม่สามารถย้อนกลับได้"
        else:
            msg = f"ลบประวัติการสแกนจำนวน {len(selected)} รายการ?\n\nการดำเนินการนี้ไม่สามารถย้อนกลับได้"

        if not messagebox.askyesno("ยืนยันการลบ", msg):
            return

        for scan_id in selected:
            delete_scan(scan_id)
        self.refresh_list()
        if self.on_history_changed:
            self.on_history_changed()

    def _select_all(self) -> None:
        """เลือกทุกแถวในตาราง เพื่อให้สแกนซ้ำ/ลบได้ทีเดียวหลายรายการ."""
        items = self.tree.get_children()
        if not items:
            return
        self.tree.selection_set(items)
        self._on_select(None)
