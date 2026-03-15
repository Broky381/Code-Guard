import tkinter as tk
from tkinter import ttk

from ui.theme import get_theme_colors
from history_manager import list_scans, load_scan


class DashboardView(ttk.Frame):
    """
    Dashboard หลักของ CodeGuard
    - แสดงการ์ดสรุป (projects, vulns, severity breakdown, coverage)
    - กล่องสำหรับ donut chart (mock)
    - ส่วนแสดง last scan + progress (mock)
    - recent scans table (mock)
    """

    def __init__(self, parent, summary, on_open_scan_by_id=None, on_open_vuln_filter=None) -> None:
        super().__init__(parent, padding=16)
        # summary เริ่มต้น (จาก mock) จะถูก override ด้วยข้อมูลจริงจาก history ภายหลัง
        self.summary = summary
        self.on_open_scan_by_id = on_open_scan_by_id
        self.on_open_vuln_filter = on_open_vuln_filter

        self.columnconfigure(0, weight=1)
        self.columnconfigure(1, weight=1)
        self.rowconfigure(2, weight=1)

        # Header
        header_frame = ttk.Frame(self)
        header_frame.grid(row=0, column=0, columnspan=2, sticky="ew")
        ttk.Label(
            header_frame,
            text="ภาพรวม",
            font=("Helvetica", 18, "bold"),
        ).pack(anchor="w")
        ttk.Label(
            header_frame,
            text="ภาพรวมสถานะความปลอดภัยของ CodeGuard",
            font=("Helvetica", 10),
        ).pack(anchor="w")

        # Summary cards (4 การ์ด)
        cards_frame = ttk.Frame(self)
        cards_frame.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(16, 8))
        for i in range(4):
            cards_frame.columnconfigure(i, weight=1)

        self._build_summary_cards(cards_frame)

        # Left: Donut chart แสดงสัดส่วนช่องโหว่ตามระดับความรุนแรง (High/Medium/Low)
        chart_frame = ttk.LabelFrame(self, text="ช่องโหว่ตามระดับความรุนแรง")
        chart_frame.grid(row=2, column=0, sticky="nsew", padx=(0, 8), pady=(8, 0))
        chart_frame.rowconfigure(0, weight=1)
        chart_frame.columnconfigure(0, weight=1)

        self.chart_canvas = tk.Canvas(
            chart_frame,
            highlightthickness=0,
        )
        self.chart_canvas.grid(row=0, column=0, sticky="nsew", padx=8, pady=8)
        # ให้กราฟขยายเต็มพื้นที่เมื่อ frame เปลี่ยนขนาด
        self.chart_canvas.bind("<Configure>", self._on_chart_resize)

        # Right: Last scan + progress + recent scans
        right_frame = ttk.Frame(self)
        right_frame.grid(row=2, column=1, sticky="nsew", padx=(8, 0), pady=(8, 0))
        right_frame.rowconfigure(2, weight=1)
        right_frame.columnconfigure(0, weight=1)

        last_scan_group = ttk.LabelFrame(right_frame, text="สถานะการสแกนล่าสุด")
        last_scan_group.grid(row=0, column=0, sticky="ew")
        self.lbl_last_project = ttk.Label(last_scan_group, text="โปรเจกต์: -")
        self.lbl_last_project.grid(row=0, column=0, sticky="w", padx=8, pady=(4, 0))
        self.lbl_last_status = ttk.Label(last_scan_group, text="สถานะ: -")
        self.lbl_last_status.grid(row=1, column=0, sticky="w", padx=8)
        self.lbl_last_counts = ttk.Label(last_scan_group, text="สูง: -   กลาง: -   ต่ำ: -")
        self.lbl_last_counts.grid(row=2, column=0, sticky="w", padx=8, pady=(0, 4))

        progress_group = ttk.LabelFrame(right_frame, text="สรุปการสแกนล่าสุด")
        progress_group.grid(row=1, column=0, sticky="ew", pady=(8, 0))
        self.lbl_last_summary = ttk.Label(
            progress_group,
            text="ยังไม่มีข้อมูลการสแกน",
        )
        self.lbl_last_summary.pack(anchor="w", padx=8, pady=(4, 4))

        recent_frame = ttk.LabelFrame(right_frame, text="การสแกนล่าสุด")
        recent_frame.grid(row=2, column=0, sticky="nsew", pady=(8, 0))
        recent_frame.rowconfigure(0, weight=1)
        recent_frame.columnconfigure(0, weight=1)

        columns = ("project", "last_scan", "high", "medium", "low", "status")
        self.recent_tree = ttk.Treeview(recent_frame, columns=columns, show="headings", height=5)
        for col, text in zip(
            columns,
            ["โปรเจกต์", "สแกนล่าสุด", "สูง", "กลาง", "ต่ำ", "สถานะ"],
        ):
            self.recent_tree.heading(col, text=text)
        self.recent_tree.column("project", width=140, anchor="w")
        self.recent_tree.column("last_scan", width=140, anchor="center")
        self.recent_tree.column("high", width=40, anchor="center")
        self.recent_tree.column("medium", width=40, anchor="center")
        self.recent_tree.column("low", width=40, anchor="center")
        self.recent_tree.column("status", width=80, anchor="center")
        self.recent_tree.grid(row=0, column=0, sticky="nsew")

        # ดับเบิลคลิก recent scan เพื่อเปิดผลสแกน (3.1)
        self.recent_tree.bind("<Double-1>", self._on_recent_double_click)

        # โหลดข้อมูลจาก history ครั้งแรก
        self.refresh_from_history()

    # ------------------------------------------------------------------ helpers
    def _build_summary_cards(self, parent: ttk.Frame) -> None:
        """สร้าง 4 การ์ดตามข้อมูล summary."""
        # Card 1: Projects scanned
        c1 = ttk.LabelFrame(parent, text="โปรเจกต์ที่สแกนแล้ว")
        c1.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        self.lbl_total_projects = ttk.Label(
            c1,
            text=str(self.summary.total_projects),
            font=("Helvetica", 20, "bold"),
        )
        self.lbl_total_projects.pack(anchor="w", padx=10, pady=(8, 0))
        ttk.Label(c1, text="โปรเจกต์ที่ใช้งาน").pack(anchor="w", padx=10, pady=(0, 8))

        # Card 2: Total vulnerabilities
        c2 = ttk.LabelFrame(parent, text="ช่องโหว่ทั้งหมด")
        c2.grid(row=0, column=1, sticky="nsew", padx=8)
        self.lbl_total_vulns = ttk.Label(
            c2,
            text=str(self.summary.total_vulnerabilities),
            font=("Helvetica", 20, "bold"),
        )
        self.lbl_total_vulns.pack(anchor="w", padx=10, pady=(8, 0))
        ttk.Label(c2, text="รวมทุกโปรเจกต์").pack(
            anchor="w", padx=10, pady=(0, 8)
        )

        # Card 3: Severity breakdown (ใช้สีจาก theme ให้อ่านง่ายใน Dark mode)
        c = get_theme_colors()
        c3 = ttk.LabelFrame(parent, text="แยกตามระดับความรุนแรง")
        c3.grid(row=0, column=2, sticky="nsew", padx=8)
        self.lbl_high = tk.Label(c3, text=f"สูง: {self.summary.high_count}", fg=c["severity_high"], bg=c.get("card_bg", "#2d2d2d"), cursor="hand2")
        self.lbl_high.pack(anchor="w", padx=10, pady=(6, 0))
        self.lbl_high.bind("<Button-1>", lambda e: self._open_vuln_filter("High"))

        self.lbl_medium = tk.Label(c3, text=f"กลาง: {self.summary.medium_count}", fg=c["severity_medium"], bg=c.get("card_bg", "#2d2d2d"), cursor="hand2")
        self.lbl_medium.pack(anchor="w", padx=10)
        self.lbl_medium.bind("<Button-1>", lambda e: self._open_vuln_filter("Medium"))

        self.lbl_low = tk.Label(c3, text=f"ต่ำ: {self.summary.low_count}", fg=c["severity_safe"], bg=c.get("card_bg", "#2d2d2d"), cursor="hand2")
        self.lbl_low.pack(anchor="w", padx=10, pady=(0, 6))
        self.lbl_low.bind("<Button-1>", lambda e: self._open_vuln_filter("Low"))

        # Card 4: Attack surface coverage
        c4 = ttk.LabelFrame(parent, text="ความครอบคลุมพื้นผิวโจมตี")
        c4.grid(row=0, column=3, sticky="nsew", padx=(8, 0))
        self.lbl_coverage = ttk.Label(
            c4,
            text=f"{self.summary.attack_surface_coverage:.0%}",
            font=("Helvetica", 20, "bold"),
        )
        self.lbl_coverage.pack(anchor="w", padx=10, pady=(8, 0))
        ttk.Label(c4, text="ตามกฎที่กำหนด").pack(
            anchor="w", padx=10, pady=(0, 8)
        )

    def _populate_recent_scans(self) -> None:
        """เติม Recent Scans จาก history_manager.list_scans() (ล่าสุดไม่เกิน 5 รายการ)."""
        for i in self.recent_tree.get_children():
            self.recent_tree.delete(i)

        scans = list_scans()
        # เอาล่าสุดไม่เกิน 5 รายการ
        for scan in scans[:5]:
            project_name = scan["project_name"]
            last_scan = scan["timestamp"]
            data = load_scan(scan["id"])
            high = medium = low = 0
            status = "Safe"
            if data:
                results = data.get("results", []) or []
                for r in results:
                    sev = r.get("severity")
                    if sev == "High":
                        high += 1
                    elif sev == "Medium":
                        medium += 1
                    elif sev == "Low":
                        low += 1
                if results:
                    status = "Vulns"
            self.recent_tree.insert(
                "",
                "end",
                iid=scan["id"],
                values=(project_name, last_scan, high, medium, low, status),
            )

    def _on_recent_double_click(self, event) -> None:
        """ดับเบิลคลิก recent scan เพื่อเปิดผลสแกนใน Scan Results ผ่าน callback ของ App."""
        if not self.recent_tree.selection():
            return
        scan_id = self.recent_tree.selection()[0]
        if self.on_open_scan_by_id:
            self.on_open_scan_by_id(scan_id)

    def _open_vuln_filter(self, severity: str) -> None:
        """ให้การ์ด H/M/L ที่ Dashboard เปิดหน้า Vulnerabilities พร้อม filter severity (3.2)."""
        if self.on_open_vuln_filter:
            self.on_open_vuln_filter(severity)

    def _on_chart_resize(self, event) -> None:
        """เรียกเมื่อ canvas สำหรับ donut chart ถูก resize เพื่อวาดกราฟให้เต็มช่อง."""
        if hasattr(self, "_last_counts"):
            h, m, l, s = self._last_counts
            self._draw_donut(h, m, l, s)

    def _draw_donut(self, high: int, medium: int, low: int, safe: int) -> None:
        """วาด donut chart อย่างง่ายบน canvas ตามจำนวน High/Medium/Low/Safe."""
        # เก็บค่าไว้ใช้ตอน resize
        self._last_counts = (high, medium, low, safe)
        self.chart_canvas.delete("all")
        total = high + medium + low + safe
        if total <= 0:
            # ไม่มีข้อมูล แสดงวงกลมสีเทา
            w = self.chart_canvas.winfo_width() or 200
            h = self.chart_canvas.winfo_height() or 200
            r_outer = min(w, h) // 2 - 10
            cx, cy = w // 2, h // 2
            self.chart_canvas.create_oval(
                cx - r_outer,
                cy - r_outer,
                cx + r_outer,
                cy + r_outer,
                fill="#444444",
                outline="",
            )
            return

        c = get_theme_colors()
        w = self.chart_canvas.winfo_width() or 200
        h = self.chart_canvas.winfo_height() or 200
        r_outer = min(w, h) // 2 - 10
        r_inner = r_outer // 2
        cx, cy = w // 2, h // 2

        start = 0.0
        for count, color_key in [
            (high, "severity_high"),
            (medium, "severity_medium"),
            (low, "severity_low"),
            (safe, "severity_safe"),
        ]:
            if count <= 0:
                continue
            extent = 360.0 * (count / total)
            self.chart_canvas.create_arc(
                cx - r_outer,
                cy - r_outer,
                cx + r_outer,
                cy + r_outer,
                start=start,
                extent=extent,
                fill=c.get(color_key, "#888888"),
                outline="",
            )
            start += extent

        # วาดรูตรงกลางให้ดูเป็น donut (ใช้สีพื้นหลังกลาง ๆ)
        self.chart_canvas.create_oval(
            cx - r_inner,
            cy - r_inner,
            cx + r_inner,
            cy + r_inner,
            fill="#222222",
            outline="#222222",
        )

    # ------------------------------------------------------------------ refresh from real history
    def refresh_from_history(self) -> None:
        """คำนวณสรุป Dashboard จาก history จริง (ใช้เมื่อ history เปลี่ยน / เริ่มเปิดหน้า)."""
        scans = list_scans()

        total_projects = len(scans)
        total_vulns = 0
        high = medium = low = 0
        all_files: set[str] = set()
        vuln_files: set[str] = set()

        last_scan_info = None
        if scans:
            last_scan_info = scans[0]

        for scan in scans:
            data = load_scan(scan["id"])
            if not data:
                continue
            results = data.get("results", []) or []
            total_vulns += len(results)

            for r in results:
                sev = r.get("severity")
                fp = r.get("file_path")
                if fp:
                    all_files.add(fp)
                if sev == "High":
                    high += 1
                    if fp:
                        vuln_files.add(fp)
                elif sev == "Medium":
                    medium += 1
                    if fp:
                        vuln_files.add(fp)
                elif sev == "Low":
                    low += 1
                    if fp:
                        vuln_files.add(fp)

            scanned_content = data.get("scanned_content", {}) or {}
            for fp in scanned_content.keys():
                all_files.add(fp)

        coverage = 0.0
        if all_files:
            coverage = len(vuln_files) / len(all_files)

        # อัปเดต card labels
        self.lbl_total_projects.config(text=str(total_projects))
        self.lbl_total_vulns.config(text=str(total_vulns))
        self.lbl_high.config(text=f"สูง: {high}")
        self.lbl_medium.config(text=f"กลาง: {medium}")
        self.lbl_low.config(text=f"ต่ำ: {low}")
        self.lbl_coverage.config(text=f"{coverage:.0%}")
        # วาด donut chart ตามจำนวน High/Medium/Low และไฟล์ที่ปลอดภัย (Safe)
        safe_count = max(len(all_files) - len(vuln_files), 0)
        self._draw_donut(high, medium, low, safe_count)

        # อัปเดตส่วนสถานะการสแกนล่าสุด + summary ถ้ามี history
        if last_scan_info:
            last_data = load_scan(last_scan_info["id"])
            last_project = last_scan_info["project_name"]
            last_ts = last_scan_info["timestamp"]
            lh = lm = ll = 0
            total_last = 0
            if last_data:
                results = last_data.get("results", []) or []
                total_last = len(results)
                for r in results:
                    sev = r.get("severity")
                    if sev == "High":
                        lh += 1
                    elif sev == "Medium":
                        lm += 1
                    elif sev == "Low":
                        ll += 1
            status_txt = "ปลอดภัย" if total_last == 0 else "พบช่องโหว่"
            self.lbl_last_project.config(text=f"โปรเจกต์: {last_project}")
            self.lbl_last_status.config(text=f"สถานะ: {status_txt}")
            self.lbl_last_counts.config(text=f"สูง: {lh}   กลาง: {lm}   ต่ำ: {ll}")
            self.lbl_last_summary.config(
                text=f"สแกนล่าสุดเมื่อ: {last_ts} | จำนวนช่องโหว่: {total_last}"
            )
        else:
            self.lbl_last_project.config(text="โปรเจกต์: -")
            self.lbl_last_status.config(text="สถานะ: -")
            self.lbl_last_counts.config(text="สูง: -   กลาง: -   ต่ำ: -")
            self.lbl_last_summary.config(text="ยังไม่มีข้อมูลการสแกน")

        # อัปเดต Recent Scans
        self._populate_recent_scans()

