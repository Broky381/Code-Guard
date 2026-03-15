import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from data.mock_data import get_mock_scan_result
from scanner import calculate_risk_score, get_safe_files
from report_exporter import export_html_report
from ui.theme import get_theme_colors


class ScanResultsView(ttk.Frame):
    """
    Scan Results View เวอร์ชันใหม่
    - ย้าย layout หลัก (summary + ตาราง findings + code viewer) จาก ResultView เดิม
    - ผูกกับ mock data จาก data.mock_data.get_mock_scan_result()
    """

    def __init__(self, parent, on_open_vulnerabilities=None, on_open_vulnerabilities_by_severity=None) -> None:
        super().__init__(parent, padding=16)
        self.on_open_vulnerabilities = on_open_vulnerabilities
        self.on_open_vulnerabilities_by_severity = on_open_vulnerabilities_by_severity
        self.scanned_content = {}
        self._current_results = []
        self._current_safe_files = []
        self._current_project_name = None

        self.rowconfigure(4, weight=2)
        self.rowconfigure(3, weight=3)
        self.columnconfigure(0, weight=1)

        # Header
        header = ttk.Label(self, text="ผลการสแกน", font=("Helvetica", 18, "bold"))
        header.grid(row=0, column=0, sticky="w")

        # ---- ส่วนที่ 1: Security Summary (ตารางด้านบน) ----
        top_frame = ttk.Frame(self)
        top_frame.grid(row=1, column=0, sticky="ew", pady=(8, 8))

        self.summary_heading = ttk.Label(
            top_frame,
            text="เลือกผลสแกนเพื่อดูรายละเอียด",
            font=("Helvetica", 12, "bold"),
        )
        self.summary_heading.pack(anchor="w")

        self.summary_table_frame = ttk.Frame(top_frame)
        self.summary_table_frame.pack(anchor="w", pady=(5, 0))
        self._summary_cells = {}

        for r, row_items in enumerate(
            [
                [
                    ("ไฟล์ทั้งหมด", "total_files"),
                    ("ไฟล์มีช่องโหว่", "vulnerable_files"),
                    ("ไฟล์ปลอดภัย", "safe_files"),
                ],
                [
                    ("สูง", "high"),
                    ("กลาง", "medium"),
                    ("ต่ำ", "low"),
                    ("คะแนนความเสี่ยง", "risk_score"),
                    ("คะแนนความปลอดภัย", "security_score"),
                ],
            ]
        ):
            for c, (label_text, key) in enumerate(row_items):
                lbl = ttk.Label(
                    self.summary_table_frame,
                    text=label_text + ":",
                    font=("Helvetica", 9),
                )
                lbl.grid(row=r, column=c * 2, sticky="w", padx=(0, 4), pady=2)
                val = tk.Label(
                    self.summary_table_frame,
                    text="",
                    font=("Helvetica", 9, "bold")
                    if key == "security_score"
                    else ("Helvetica", 9),
                )
                val.grid(
                    row=r, column=c * 2 + 1, sticky="w", padx=(0, 12), pady=2
                )
                self._summary_cells[key] = val

        # กดช่อง High/Medium/Low ในสรุป → เปิดหน้าช่องโหว่กรองเฉพาะระดับนั้นของโปรเจกต์นี้
        for sev_key, sev_value in [("high", "High"), ("medium", "Medium"), ("low", "Low")]:
            cell = self._summary_cells[sev_key]
            cell.bind("<Button-1>", lambda e, s=sev_value: self._on_summary_severity_click(s))
            try:
                cell.config(cursor="hand2")
            except Exception:
                pass

        self._tree_style = ttk.Style()
        # เส้นคั่นระหว่าง Summary กับตาราง findings (1.1 visual hierarchy)
        sep = ttk.Separator(self, orient=tk.HORIZONTAL)
        sep.grid(row=2, column=0, sticky="ew", pady=(0, 8))

        # ---- ส่วนที่ 3: toolbar เรียง/กรอง + ตาราง findings ----
        issue_frame = ttk.Frame(self)
        issue_frame.grid(row=3, column=0, sticky="nsew", pady=(0, 4))
        issue_frame.rowconfigure(1, weight=1)
        issue_frame.columnconfigure(0, weight=1)

        toolbar = ttk.Frame(issue_frame)
        toolbar.grid(row=0, column=0, sticky="ew", pady=(0, 4))
        ttk.Label(toolbar, text="เรียง:").pack(side=tk.LEFT, padx=(0, 4))
        self.sort_var = tk.StringVar(value="ตามไฟล์/บรรทัด")
        self.sort_combo = ttk.Combobox(
            toolbar,
            textvariable=self.sort_var,
            values=("ตามไฟล์/บรรทัด", "ตามระดับ (สูงก่อน)"),
            state="readonly",
            width=24,
        )
        self.sort_combo.pack(side=tk.LEFT, padx=(0, 8))
        self.sort_combo.bind("<<ComboboxSelected>>", lambda e: self._refresh_issue_tree())

        ttk.Label(toolbar, text="กรอง:").pack(side=tk.LEFT, padx=(8, 4))
        self.filter_var = tk.StringVar(value="ทั้งหมด")
        self.filter_combo = ttk.Combobox(
            toolbar,
            textvariable=self.filter_var,
            values=("ทั้งหมด", "สูงเท่านั้น", "กลางเท่านั้น", "ต่ำเท่านั้น", "ปลอดภัยเท่านั้น"),
            state="readonly",
            width=16,
        )
        self.filter_combo.pack(side=tk.LEFT, padx=(0, 4))
        self.filter_combo.bind(
            "<<ComboboxSelected>>", lambda e: self._refresh_issue_tree()
        )

        self.export_btn = ttk.Button(
            toolbar, text="ส่งออกรายงาน", command=self._export_report
        )
        self.export_btn.pack(side=tk.LEFT, padx=(12, 0))

        self.issue_tree = ttk.Treeview(
            issue_frame,
            columns=("severity", "file", "line", "rule_id", "issue"),
            show="headings",
        )
        self.issue_tree.heading("severity", text="ระดับ")
        self.issue_tree.heading("file", text="ไฟล์")
        self.issue_tree.heading("line", text="บรรทัด")
        self.issue_tree.heading("rule_id", text="Rule ID")
        self.issue_tree.heading("issue", text="รายละเอียด")

        self.issue_tree.column("severity", width=80, anchor="center")
        self.issue_tree.column("file", width=240, anchor="w")
        self.issue_tree.column("line", width=60, anchor="center")
        self.issue_tree.column("rule_id", width=110, anchor="w")
        self.issue_tree.column("issue", width=260, anchor="w")

        scroll_issue = ttk.Scrollbar(
            issue_frame, orient=tk.VERTICAL, command=self.issue_tree.yview
        )
        self.issue_tree.configure(yscrollcommand=scroll_issue.set)
        self.issue_tree.grid(row=1, column=0, sticky="nsew")
        scroll_issue.grid(row=1, column=1, sticky="ns")

        self.issue_tree.bind("<<TreeviewSelect>>", self.on_issue_select)
        self.issue_tree.bind("<Double-1>", self._on_issue_double_click)

        # ---- ส่วนที่ 4: โค้ดวิวเวอร์ (line numbers, label ไฟล์, highlight, scroll) ----
        code_frame = ttk.Frame(self)
        code_frame.grid(row=4, column=0, sticky="nsew", pady=(4, 0))
        code_frame.rowconfigure(1, weight=1)
        code_frame.columnconfigure(0, weight=1)

        self.code_file_label = ttk.Label(code_frame, text="", font=("Helvetica", 9))
        self.code_file_label.grid(
            row=0, column=0, columnspan=3, sticky="w", pady=(0, 2)
        )

        code_inner = ttk.Frame(code_frame)
        code_inner.grid(row=1, column=0, sticky="nsew")
        code_inner.rowconfigure(0, weight=1)
        code_inner.columnconfigure(1, weight=1)

        self.line_num_text = tk.Text(
            code_inner,
            wrap="none",
            font=("Courier New", 10),
            width=5,
            state="disabled",
            takefocus=0,
            relief=tk.FLAT,
            padx=4,
        )
        self.code_text = tk.Text(
            code_inner,
            wrap="none",
            font=("Courier New", 10),
            state="disabled",
        )
        ys = ttk.Scrollbar(code_inner, orient=tk.VERTICAL, command=self._code_yscroll)
        xs = ttk.Scrollbar(code_frame, orient=tk.HORIZONTAL, command=self.code_text.xview)
        self.code_text["xscrollcommand"] = xs.set

        self.line_num_text.grid(row=0, column=0, sticky="ns")
        self.code_text.grid(row=0, column=1, sticky="nsew")
        ys.grid(row=0, column=2, sticky="ns")
        xs.grid(row=2, column=0, sticky="ew")

        self.code_text["yscrollcommand"] = lambda f, l: (
            ys.set(f, l),
            self.line_num_text.yview_moveto(f),
        )

        self._apply_theme_colors()

        # Empty state (1.2): ข้อความกลางจอเมื่อยังไม่มี scan ที่เปิด
        self._empty_label = ttk.Label(
            self,
            text="เลือกโปรเจกต์จากหน้า โปรเจกต์ เพื่อดูผลสแกน\nหรือกด สแกนใหม่ เพื่อเริ่มสแกน",
            font=("Helvetica", 11),
            justify=tk.CENTER,
        )
        self._empty_label.grid(row=3, column=0, rowspan=2, sticky="nsew", pady=20)
        self._empty_label.grid_remove()  # ซ่อนไว้ก่อน ถ้ามีข้อมูลจะไม่แสดง

        # โหลด mock data ชุดแรก (ถ้าไม่ต้องการ empty state ตอนเปิดแอป ให้ comment บรรทัดถัดไป)
        self._load_mock_data()

    def _apply_theme_colors(self) -> None:
        """ใช้สีตามธีม (Dark) ให้ตัวอักษรและ code viewer อ่านง่าย"""
        c = get_theme_colors()
        for key, w in self._summary_cells.items():
            w.config(background=c.get("summary_bg", "#2d2d2d"))
            if key == "safe_files":
                w.config(foreground=c["severity_safe"])
            elif key in ("high", "medium", "low"):
                w.config(foreground=c["severity_" + key])
            else:
                w.config(foreground=c["text_fg"])
        self._tree_style.map("Treeview", background=[("selected", c["treeview_selected"])])
        self.issue_tree.tag_configure("high", foreground=c["severity_high"])
        self.issue_tree.tag_configure("medium", foreground=c["severity_medium"])
        self.issue_tree.tag_configure("low", foreground=c["severity_low"])
        self.issue_tree.tag_configure("safe", foreground=c["severity_safe"])
        self.line_num_text.config(background=c["code_linenum_bg"], foreground=c["code_linenum_fg"])
        self.code_text.config(background=c["code_bg"], foreground=c["code_fg"])
        self.code_text.tag_configure("highlight", background=c["code_highlight_bg"])

    # ------------------------------------------------------------------ data / logic
    def _load_mock_data(self) -> None:
        """โหลด mock scan result ชุดเริ่มต้นผ่าน load_from_scan_data เพื่อใช้ logic เดียวกันกับ history."""
        mock = get_mock_scan_result()
        scan_data = {
            "scanned_content": mock.scanned_content,
            "results": mock.results,
            "safe_files": mock.safe_files,
        }
        self.load_from_scan_data(scan_data)

    def clear_view(self) -> None:
        """เคลียร์ summary + ตาราง + code viewer (ใช้ได้ทั้งตอนเปิด scan ใหม่หรือหลังลบ)."""
        self.summary_heading.config(
            text="เลือกผลสแกนเพื่อดูรายละเอียด",
        )
        for key in self._summary_cells:
            self._summary_cells[key].config(text="")
        self._current_results = []
        self._current_safe_files = []
        self._current_project_name = None
        self._current_security_score = None
        for i in self.issue_tree.get_children():
            self.issue_tree.delete(i)
        self.code_file_label.config(text="")
        self.line_num_text.config(state="normal")
        self.line_num_text.delete("1.0", tk.END)
        self.line_num_text.config(state="disabled")
        self.code_text.config(state="normal")
        self.code_text.delete("1.0", tk.END)
        self.code_text.config(state="disabled")
        # (1.2) แสดง empty state เมื่อเคลียร์แล้วไม่มีข้อมูล
        self._empty_label.grid(row=3, column=0, rowspan=2, sticky="nsew", pady=20)
        self._update_export_button_state()

    def load_from_scan_data(self, scan_data: dict | None) -> None:
        """โหลดผลสแกนจาก dict (รองรับทั้ง mock และ history_manager.load_scan())."""
        self.clear_view()
        if not scan_data:
            return

        meta = scan_data.get("_metadata") or {}
        self._current_project_name = meta.get("project_name") or ""
        self._current_security_score = scan_data.get("security_score")

        self.scanned_content = scan_data.get("scanned_content", {}) or {}
        results = scan_data.get("results", []) or []
        safe_files = scan_data.get("safe_files")
        if not safe_files:
            safe_files = get_safe_files(self.scanned_content, results)

        total_files = len(self.scanned_content)
        vulnerable_files = len({r.get("file_path") for r in results}) if results else 0
        safe_count = len(safe_files)

        summary = scan_data.get("summary") or {}
        high = summary.get("high") or sum(
            1 for r in results if r.get("severity") == "High"
        )
        medium = summary.get("medium") or sum(
            1 for r in results if r.get("severity") == "Medium"
        )
        low = summary.get("low") or sum(
            1 for r in results if r.get("severity") == "Low"
        )

        risk_score = summary.get("total_risk")
        if risk_score is None:
            risk_score = high * 3 + medium * 2 + low

        security_score = scan_data.get("security_score")
        if security_score is None:
            security_score = calculate_risk_score(results)

        self._summary_cells["total_files"].config(text=str(total_files))
        self._summary_cells["vulnerable_files"].config(text=str(vulnerable_files))
        self._summary_cells["safe_files"].config(text=str(safe_count))
        self._summary_cells["high"].config(text=str(high))
        self._summary_cells["medium"].config(text=str(medium))
        self._summary_cells["low"].config(text=str(low))
        self._summary_cells["risk_score"].config(text=str(risk_score))
        self._summary_cells["security_score"].config(text=f"{security_score}/100")

        if not results:
            self.summary_heading.config(
                text=(
                    "ไม่พบช่องโหว่ — คะแนนความปลอดภัย: 100/100 | "
                    f"จำนวนไฟล์ที่สแกน: {total_files}"
                )
            )
        else:
            self.summary_heading.config(text="สรุปความปลอดภัย")

        self._current_results = list(results)
        self._current_safe_files = list(safe_files)
        self._refresh_issue_tree()
        # (1.2) ซ่อน empty state เมื่อมีข้อมูล
        self._empty_label.grid_remove()
        self._update_export_button_state()

    def _update_export_button_state(self) -> None:
        """(1.5) เปิด/ปิดปุ่ม Export ตามว่ามี findings หรือไม่"""
        if hasattr(self, "export_btn"):
            self.export_btn.config(state=tk.NORMAL if self._current_results else tk.DISABLED)

    def _refresh_issue_tree(self) -> None:
        for i in self.issue_tree.get_children():
            self.issue_tree.delete(i)

        sort_by = self.sort_var.get()
        filter_by = self.filter_var.get()
        severity_order = {"High": 0, "Medium": 1, "Low": 2}

        results = self._current_results
        safe_files = self._current_safe_files

        if filter_by == "สูงเท่านั้น":
            results = [r for r in results if r.get("severity") == "High"]
            safe_files = []
        elif filter_by == "กลางเท่านั้น":
            results = [r for r in results if r.get("severity") == "Medium"]
            safe_files = []
        elif filter_by == "ต่ำเท่านั้น":
            results = [r for r in results if r.get("severity") == "Low"]
            safe_files = []
        elif filter_by == "ปลอดภัยเท่านั้น":
            results = []
            safe_files = self._current_safe_files

        if sort_by == "ตามระดับ (สูงก่อน)":
            results = sorted(
                results,
                key=lambda r: (
                    severity_order.get(r.get("severity"), 99),
                    r.get("file_path", ""),
                    r.get("line", 0),
                ),
            )
        else:
            results = sorted(
                results,
                key=lambda r: (r.get("file_path", ""), r.get("line", 0)),
            )

        for result in results:
            sev = result.get("severity", "Unknown")
            tag = ""
            if sev == "High":
                tag = "high"
            elif sev == "Medium":
                tag = "medium"
            elif sev == "Low":
                tag = "low"
            self.issue_tree.insert(
                "",
                "end",
                values=(
                    sev,
                    result.get("file_path", ""),
                    result.get("line", ""),
                    result.get("id", ""),
                    result.get("issue", ""),
                ),
                tags=(tag,) if tag else (),
            )

        for f in safe_files:
            self.issue_tree.insert(
                "",
                "end",
                values=("SAFE", f, "-", "", "No vulnerabilities found"),
                tags=("safe",),
            )

    # ------------------------------------------------------------------ code viewer
    def _code_yscroll(self, *args) -> None:
        self.code_text.yview(*args)

    def on_issue_select(self, event) -> None:
        if not self.issue_tree.selection():
            return

        selected_issue = self.issue_tree.item(self.issue_tree.selection()[0])["values"]
        severity, file_path, line_num = selected_issue[0], selected_issue[1], selected_issue[2]

        # (1.3) แถว SAFE: แสดงโค้ดแบบเดิม (มีเนื้อหาใน scanned_content ก็โชว์, ไม่มี highlight)
        if severity == "SAFE":
            if file_path in self.scanned_content:
                content = self.scanned_content[file_path]
                lines = content.splitlines()
                line_count = len(lines) if lines else 1
                self.code_file_label.config(text="ไฟล์: " + str(file_path))
                self.line_num_text.config(state="normal")
                self.line_num_text.delete("1.0", tk.END)
                self.line_num_text.insert(
                    "1.0",
                    "\n".join(str(i) for i in range(1, line_count + 1))
                    + ("\n" if line_count > 0 else ""),
                )
                self.line_num_text.config(state="disabled")
                self.code_text.config(state="normal")
                self.code_text.delete("1.0", tk.END)
                self.code_text.insert("1.0", content)
                self.code_text.tag_remove("highlight", "1.0", tk.END)
                self.code_text.config(state="disabled")
            else:
                self.code_file_label.config(text="ไฟล์: " + str(file_path))
                self.line_num_text.config(state="normal")
                self.line_num_text.delete("1.0", tk.END)
                self.line_num_text.config(state="disabled")
                self.code_text.config(state="normal")
                self.code_text.delete("1.0", tk.END)
                self.code_text.insert(
                    "1.0",
                    f"ไม่มีไฟล์นี้ในเนื้อหาที่สแกน:\n{file_path}",
                )
                self.code_text.config(state="disabled")
            return

        # (1.4) ไฟล์ไม่อยู่ใน scanned_content: แจ้งแทนการไม่แสดงอะไร
        if file_path not in self.scanned_content:
            self.code_file_label.config(text="ไฟล์: " + str(file_path))
            self.line_num_text.config(state="normal")
            self.line_num_text.delete("1.0", tk.END)
            self.line_num_text.config(state="disabled")
            self.code_text.config(state="normal")
            self.code_text.delete("1.0", tk.END)
            self.code_text.insert(
                "1.0",
                f"ไม่มีไฟล์นี้ในเนื้อหาที่สแกน:\n{file_path}\n\n(อาจไม่ได้โหลดเนื้อหาไฟล์นี้)",
            )
            self.code_text.tag_remove("highlight", "1.0", tk.END)
            self.code_text.config(state="disabled")
            return

        content = self.scanned_content[file_path]
        lines = content.splitlines()
        line_count = len(lines) if lines else 1

        self.code_file_label.config(text="ไฟล์: " + file_path)
        self.line_num_text.config(state="normal")
        self.line_num_text.delete("1.0", tk.END)
        self.line_num_text.insert(
            "1.0",
            "\n".join(str(i) for i in range(1, line_count + 1))
            + ("\n" if line_count > 0 else ""),
        )
        self.line_num_text.config(state="disabled")

        self.code_text.config(state="normal")
        self.code_text.delete("1.0", tk.END)
        self.code_text.insert("1.0", content)
        self.code_text.tag_remove("highlight", "1.0", tk.END)

        if str(line_num).isdigit():
            line_start = f"{line_num}.0"
            line_end = f"{line_num}.end"
            self.code_text.tag_add("highlight", line_start, line_end)
            self.code_text.see(line_start)

        self.code_text.config(state="disabled")

    def _on_issue_double_click(self, event) -> None:
        if not self.issue_tree.selection():
            return
        selected = self.issue_tree.item(self.issue_tree.selection()[0])["values"]
        if not selected or len(selected) < 2:
            return
        severity, file_path = selected[0], selected[1]
        if severity == "SAFE":
            return
        if callable(self.on_open_vulnerabilities):
            self.on_open_vulnerabilities(severity, file_path)

    def _on_summary_severity_click(self, severity: str) -> None:
        """เมื่อกดช่อง High/Medium/Low ในสรุป → เปิดหน้าช่องโหว่กรองเฉพาะระดับนั้นของโปรเจกต์นี้"""
        if not callable(getattr(self, "on_open_vulnerabilities_by_severity", None)):
            return
        project_name = getattr(self, "_current_project_name", None) or ""
        if not project_name:
            return
        self.on_open_vulnerabilities_by_severity(severity, project_name)

    # ------------------------------------------------------------------ export
    def _export_report(self) -> None:
        """Export รายการ findings ปัจจุบันเป็น HTML report (ใช้ได้จริง)."""
        if not self._current_results:
            if not messagebox.askyesno(
                "ส่งออกรายงานโดยไม่มีรายการช่องโหว่?",
                "ผลสแกนปัจจุบันไม่มีช่องโหว่\n\nต้องการส่งออกรายงานว่างหรือไม่?",
                parent=self,
            ):
                return
            export_results = []
            summary = None
        else:
            export_results = []
            high = sum(1 for r in self._current_results if r.get("severity") == "High")
            medium = sum(1 for r in self._current_results if r.get("severity") == "Medium")
            low = sum(1 for r in self._current_results if r.get("severity") == "Low")
            summary = {
                "high": high,
                "medium": medium,
                "low": low,
                "security_score": getattr(self, "_current_security_score", None),
            }
            for r in self._current_results:
                file_path = r.get("file_path", "")
                line = r.get("line", 0)
                issue = r.get("issue", "")
                content = r.get("content")
                if not content and file_path in self.scanned_content:
                    line_int = line if isinstance(line, int) else (int(line) if isinstance(line, str) and str(line).isdigit() else None)
                    if line_int is not None:
                        lines = self.scanned_content[file_path].splitlines()
                        if 1 <= line_int <= len(lines):
                            content = lines[line_int - 1]
                export_results.append(
                    {
                        "file_path": file_path,
                        "line": line,
                        "issue": issue,
                        "content": content or "",
                        "severity": r.get("severity", ""),
                        "id": r.get("id", ""),
                    }
                )

        path = filedialog.asksaveasfilename(
            title="ส่งออกรายงาน",
            defaultextension=".html",
            filetypes=[("HTML", "*.html"), ("ทุกไฟล์", "*.*")],
        )
        if not path:
            return
        try:
            export_html_report(
                export_results,
                path,
                project_name=getattr(self, "_current_project_name", None) or "",
                summary=summary,
            )
            messagebox.showinfo(
                "ส่งออกเสร็จสิ้น",
                "บันทึกรายงานที่:\n" + path,
                parent=self,
            )
        except IOError as e:
            messagebox.showerror(
                "ส่งออกรายงานไม่สำเร็จ",
                str(e),
                parent=self,
            )
