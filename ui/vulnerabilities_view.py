import tkinter as tk
from tkinter import ttk

from history_manager import list_scans, load_scan
from ui.theme import get_theme_colors


class VulnerabilitiesView(ttk.Frame):
    """
    Vulnerabilities View
    - แสดงรายการช่องโหว่จาก history ทั้งหมด (flatten จากทุกโปรเจกต์)
    - รองรับ filter ตาม severity (High / Medium / Low) จาก Dashboard
    """

    def __init__(self, parent) -> None:
        super().__init__(parent, padding=16)
        self.current_filter: str | None = None
        self.current_file_filter: str | None = None
        self.current_project_filter: str | None = None
        self._row_data: list[dict] = []

        header = ttk.Label(
            self,
            text="ช่องโหว่",
            font=("Helvetica", 18, "bold"),
        )
        header.grid(row=0, column=0, sticky="w")

        self.filter_label = ttk.Label(
            self,
            text="กรอง: (ทุก severity)",
            font=("Helvetica", 10),
            foreground="gray",
        )
        self.filter_label.grid(row=1, column=0, sticky="w", pady=(4, 8))

        # ตารางรายการ vulnerabilities
        table_frame = ttk.Frame(self)
        table_frame.grid(row=2, column=0, sticky="nsew")
        self.rowconfigure(2, weight=2)
        self.rowconfigure(3, weight=1)
        self.columnconfigure(0, weight=1)
        table_frame.rowconfigure(0, weight=1)
        table_frame.columnconfigure(0, weight=1)

        columns = ("severity", "project", "file", "line", "rule_id", "issue")
        self.tree = ttk.Treeview(table_frame, columns=columns, show="headings")
        self.tree.heading("severity", text="ระดับ")
        self.tree.heading("project", text="โปรเจกต์")
        self.tree.heading("file", text="ไฟล์")
        self.tree.heading("line", text="บรรทัด")
        self.tree.heading("rule_id", text="Rule ID")
        self.tree.heading("issue", text="รายละเอียด")

        self.tree.column("severity", width=80, anchor="center")
        self.tree.column("project", width=140, anchor="w")
        self.tree.column("file", width=220, anchor="w")
        self.tree.column("line", width=60, anchor="center")
        self.tree.column("rule_id", width=110, anchor="w")
        self.tree.column("issue", width=260, anchor="w")

        vsb = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")

        # สีตาม severity
        c = get_theme_colors()
        self.tree.tag_configure("high", foreground=c["severity_high"])
        self.tree.tag_configure("medium", foreground=c["severity_medium"])
        self.tree.tag_configure("low", foreground=c["severity_low"])

        # แสดงรายละเอียดในหน้านี้เลย (metadata + issue) ใต้ตาราง
        detail_frame = ttk.Frame(self)
        detail_frame.grid(row=3, column=0, sticky="nsew", pady=(6, 0))
        detail_frame.columnconfigure(0, weight=1)
        ttk.Label(
            detail_frame,
            text="รายละเอียด",
            font=("Helvetica", 11, "bold"),
        ).grid(row=0, column=0, sticky="w")
        self.detail_text = tk.Text(
            detail_frame,
            height=8,
            wrap="word",
            font=("Helvetica", 9),
            state="disabled",
        )
        self.detail_text.grid(row=1, column=0, sticky="nsew", pady=(2, 0))

        # สรุปจำนวนด้านล่าง
        self.summary_label = ttk.Label(
            self,
            text="",
            font=("Helvetica", 9),
            foreground="gray",
        )
        self.summary_label.grid(row=4, column=0, sticky="w", pady=(4, 0))

        # bind เลือกแถวเพื่ออัปเดตรายละเอียด
        self.tree.bind("<<TreeviewSelect>>", self._on_select)

        self._refresh_from_history()

    def _set_detail(self, text: str) -> None:
        self.detail_text.config(state="normal")
        self.detail_text.delete("1.0", tk.END)
        self.detail_text.insert("1.0", text)
        self.detail_text.config(state="disabled")

    def _refresh_from_history(self) -> None:
        """อ่าน history ทั้งหมดแล้ว flatten เป็นรายการ vulnerabilities ตาม filter ปัจจุบัน. เก็บ _row_data ไว้ใช้โชว์ snippet."""
        for i in self.tree.get_children():
            self.tree.delete(i)
        self._row_data = []

        scans = list_scans()
        total_count = 0

        for scan in scans:
            scan_id = scan["id"]
            project_name = scan["project_name"]
            data = load_scan(scan_id)
            if not data:
                continue
            results = data.get("results", []) or []
            for r in results:
                sev = r.get("severity", "Unknown")
                if self.current_filter and sev != self.current_filter:
                    continue
                file_path = r.get("file_path", "")
                if self.current_file_filter and file_path != self.current_file_filter:
                    continue
                if self.current_project_filter and project_name != self.current_project_filter:
                    continue
                line = r.get("line", "")
                rule_id = r.get("id", "")
                issue = r.get("issue", "")
                tag = None
                if sev == "High":
                    tag = "high"
                elif sev == "Medium":
                    tag = "medium"
                elif sev == "Low":
                    tag = "low"
                idx = len(self._row_data)
                self._row_data.append({
                    "scan_id": scan_id,
                    "project": project_name,
                    "file_path": file_path,
                    "line": line,
                    "rule_id": rule_id,
                    "issue": issue,
                    "severity": sev,
                })
                self.tree.insert(
                    "",
                    "end",
                    iid=str(idx),
                    values=(sev, project_name, file_path, line, rule_id, issue),
                    tags=(tag,) if tag else (),
                )
                total_count += 1

        if self.current_filter and self.current_project_filter:
            self.summary_label.config(
                text=f"พบ {total_count} รายการ (severity = {self.current_filter}, โปรเจกต์ = {self.current_project_filter})"
            )
        elif self.current_filter and self.current_file_filter:
            self.summary_label.config(
                text=f"พบ {total_count} รายการ (severity = {self.current_filter}, file = {self.current_file_filter})"
            )
        elif self.current_filter:
            self.summary_label.config(
                text=f"พบ {total_count} รายการ (severity = {self.current_filter})"
            )
        elif self.current_project_filter:
            self.summary_label.config(
                text=f"พบ {total_count} รายการ (โปรเจกต์ = {self.current_project_filter})"
            )
        else:
            self.summary_label.config(
                text=f"พบ {total_count} รายการช่องโหว่จากทุก severity"
            )

    def set_filter(self, severity: str | None) -> None:
        """ให้ Dashboard/Scan Results ตั้ง filter ตาม severity (High/Medium/Low)."""
        self.current_filter = severity
        self.current_file_filter = None
        self.current_project_filter = None
        if severity:
            self.filter_label.config(text=f"กรอง: Severity = {severity}")
        else:
            self.filter_label.config(text="กรอง: (ทุก severity)")
        self._refresh_from_history()

    def set_filters(self, severity: str | None, file_path: str | None) -> None:
        """ตั้ง filter ทั้งตาม severity และตามไฟล์ (ใช้เมื่อดับเบิลคลิกจาก Scan Results)."""
        self.current_filter = severity
        self.current_file_filter = file_path
        self.current_project_filter = None
        if severity and file_path:
            self.filter_label.config(text=f"กรอง: Severity = {severity}, File = {file_path}")
        elif severity:
            self.filter_label.config(text=f"กรอง: Severity = {severity}")
        elif file_path:
            self.filter_label.config(text=f"กรอง: File = {file_path}")
        else:
            self.filter_label.config(text="กรอง: (ทุก severity)")
        self._refresh_from_history()

    def set_filter_by_severity_and_project(self, severity: str, project_name: str) -> None:
        """ตั้ง filter ตาม severity และโปรเจกต์ (ใช้เมื่อกดช่อง High/Medium/Low ในผลสแกน)."""
        self.current_filter = severity
        self.current_file_filter = None
        self.current_project_filter = project_name
        self.filter_label.config(text=f"กรอง: Severity = {severity}, โปรเจกต์ = {project_name}")
        self._refresh_from_history()

    def refresh(self) -> None:
        """รีโหลดรายการช่องโหว่จาก history (ใช้สำหรับอัปเดตแบบ real-time)."""
        self._refresh_from_history()

    def _on_select(self, event) -> None:
        """เมื่อเลือก vulnerability ในตาราง ให้แสดงรายละเอียด + code snippet ใน pane ด้านล่าง (ในหน้านี้เลย)."""
        if not self.tree.selection():
            self._set_detail("")
            return
        item_id = self.tree.selection()[0]
        try:
            idx = int(item_id)
        except ValueError:
            self._set_detail("")
            return
        if not hasattr(self, "_row_data") or idx < 0 or idx >= len(self._row_data):
            self._set_detail("")
            return
        row = self._row_data[idx]
        severity = row["severity"]
        project = row["project"]
        file_path = row["file_path"]
        line = row["line"]
        rule_id = row["rule_id"]
        issue = row["issue"]
        scan_id = row["scan_id"]

        detail_lines = [
            f"โปรเจกต์ : {project}",
            f"ระดับ   : {severity}",
            f"ไฟล์    : {file_path}",
            f"บรรทัด  : {line}",
            f"Rule ID : {rule_id or '-'}",
            "",
            "รายละเอียด:",
            str(issue or ""),
        ]

        # โหลด code snippet จาก scan (บรรทัดที่เกี่ยวข้อง)
        line_num = None
        if isinstance(line, int):
            line_num = line
        elif isinstance(line, str) and line.isdigit():
            line_num = int(line)
        if line_num is not None and file_path:
            data = load_scan(scan_id)
            if data:
                content = (data.get("scanned_content") or {}).get(file_path)
                if content:
                    lines = content.splitlines()
                    if 1 <= line_num <= len(lines):
                        snippet = lines[line_num - 1].strip()
                        detail_lines.append("")
                        detail_lines.append(f"โค้ดบรรทัด {line_num}:")
                        detail_lines.append(snippet if snippet else "(ว่าง)")
                    else:
                        detail_lines.append("")
                        detail_lines.append(f"โค้ดบรรทัด {line_num}: (ไม่พบบรรทัดในเนื้อหา)")

        self._set_detail("\n".join(detail_lines))

