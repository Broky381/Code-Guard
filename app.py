import os
import sys
import tkinter as tk
from tkinter import ttk, filedialog, simpledialog, messagebox

import sv_ttk
import yaml

from ui.sidebar import Sidebar
from ui.dashboard_view import DashboardView
from ui.projects_view import ProjectsView
from ui.scan_results_view import ScanResultsView
from ui.vulnerabilities_view import VulnerabilitiesView
from ui.rules_view import RulesView
from ui.settings_view import SettingsView
from ui.new_scan_dialog import NewScanDialog
from data import mock_data
from scanner import (
    load_rules,
    load_config,
    scan_directory,
    scan_project,
    calculate_risk_score,
    get_safe_files,
    build_scan_summary,
)
from history_manager import save_scan, load_scan
from github_scanner import clone_and_scan


def _prompt_project_name(default_name: str) -> str | None:
    """ถามชื่อโปรเจกต์จากผู้ใช้ คืน None ถ้าผู้ใช้ยกเลิก."""
    return simpledialog.askstring(
        "ชื่อโปรเจกต์",
        "ชื่อที่แสดงในประวัติการสแกน:",
        initialvalue=default_name,
    )


def _format_scan_error(err_msg: str) -> str:
    """แปลงข้อความ error จากสแกนเป็นข้อความที่ผู้ใช้เข้าใจและมีแนวทางแก้ (reuse logic จาก GUI เดิม)."""
    s = (err_msg or "").lower()
    if "git" in s and ("not found" in s or "not recognized" in s or "ไม่พบ" in s):
        return (
            "ไม่พบคำสั่ง Git ในระบบ\n\n"
            "แนวทาง: ติดตั้ง Git แล้วเพิ่มเข้า PATH ของระบบ "
            "(หรือเปิด terminal ใหม่หลังติดตั้ง)"
        )
    if "path" in s or "no such file" in s or "cannot find" in s or "file not found" in s:
        return (
            "ไม่พบ path ที่ระบุ\n\n"
            "แนวทาง: ตรวจสอบว่าโฟลเดอร์หรือไฟล์มีอยู่จริง และ path ถูกต้อง"
        )
    if "github" in s or "clone" in s or "connection" in s or "network" in s:
        return (
            "เกิดข้อผิดพลาดในการเชื่อมต่อหรือ clone repository\n\n"
            "แนวทาง: ตรวจสอบว่า URL อยู่ในรูปแบบ "
            "https://github.com/username/repo-name และการเชื่อมต่ออินเทอร์เน็ตปกติ\n\n"
            f"รายละเอียด: {err_msg}"
        )
    return (
        "สแกนล้มเหลว\n\n"
        "แนวทาง: ตรวจสอบ path หรือการเชื่อมต่อ (สำหรับ GitHub)\n\n"
        f"รายละเอียด: {err_msg}"
    )


class CodeGuardApp(tk.Tk):
    """
    แอปหลักเวอร์ชันใหม่ (Cybersecurity Dashboard)
    - ใช้ Sidebar + Content Area
    - ผูกกับ views หลัก: Dashboard, Projects, Scan Results, Vulnerabilities, Rules, Settings
    - รอบแรกใช้ mock_data เป็นแหล่งข้อมูลแทน scanner จริง
    """

    def __init__(self) -> None:
        super().__init__()
        self.title("CodeGuard")
        self.geometry("1400x840")

        # เริ่มด้วย Dark Theme ตามคอนเซปต์
        sv_ttk.set_theme("dark")

        # เตรียม mock data สำหรับ Dashboard; Projects ใช้ history จริง
        self._dashboard_summary = mock_data.get_mock_dashboard_summary()

        # โหลด rules ปัจจุบันสำหรับใช้กับ scanner engine
        self.regex_rules, self.ast_rules = load_rules()

        # โครง layout หลัก: ซ้าย Sidebar, ขวา Content + status bar ด้านล่าง
        self.columnconfigure(1, weight=1)
        self.rowconfigure(0, weight=1)

        self.sidebar = Sidebar(self, on_nav=self.show_view)
        self.sidebar.grid(row=0, column=0, sticky="nsw")

        self.content_container = ttk.Frame(self)
        self.content_container.grid(row=0, column=1, sticky="nsew")
        self.content_container.rowconfigure(0, weight=1)
        self.content_container.columnconfigure(0, weight=1)

        status_frame = ttk.Frame(self)
        status_frame.grid(row=1, column=0, columnspan=2, sticky="ew")
        self.status_label = ttk.Label(
            status_frame,
            text="พร้อม",
            anchor="w",
            padding=(8, 2),
        )
        self.status_label.pack(fill="x")

        # สร้าง views หลัก (หนึ่ง instance ต่อ type)
        scan_results_view = ScanResultsView(
            self.content_container,
            on_open_vulnerabilities=self.open_vulnerabilities_with_severity_and_file,
            on_open_vulnerabilities_by_severity=self.open_vulnerabilities_with_severity_and_project,
        )
        self.views = {
            "dashboard": DashboardView(
                self.content_container,
                summary=self._dashboard_summary,
                on_open_scan_by_id=self.open_scan_in_results_by_id,
                on_open_vuln_filter=self.open_vulnerabilities_with_filter,
            ),
            "projects": ProjectsView(
                self.content_container,
                on_open_scan=self.open_scan_in_results,
                on_new_scan=self.start_new_directory_scan,
                on_rescan=self.rescan_scan,
                on_history_changed=self.notify_history_changed,
            ),
            "scan_results": scan_results_view,
            "vulnerabilities": VulnerabilitiesView(self.content_container),
            "rules": RulesView(
                self.content_container,
                get_config=self.load_main_config,
                save_config=self.save_main_config,
                on_reload_rules=self.reload_rules,
            ),
            "settings": SettingsView(
                self.content_container,
                on_languages_changed=self._on_languages_changed,
            ),
        }
        for view in self.views.values():
            view.grid(row=0, column=0, sticky="nsew")

        self.current_view_key = None
        self.show_view("dashboard")

    def _on_languages_changed(self) -> None:
        """เรียกเมื่อผู้ใช้เพิ่มภาษาจาก Settings — โหลด rules ใหม่และอัปเดตรายการโฟลเดอร์ใน Rules."""
        self.reload_rules()
        rules_view = self.views.get("rules")
        if hasattr(rules_view, "refresh_folder_options"):
            rules_view.refresh_folder_options()

    def show_view(self, key: str) -> None:
        """เปลี่ยนหน้าตาม key จาก Sidebar."""
        if key not in self.views:
            return
        self.current_view_key = key
        view = self.views[key]
        view.tkraise()
        self.sidebar.set_active(key)

    def load_main_config(self):
        """โหลด config จาก .codeguard.yaml ที่ project root (เทียบ gui.py)."""
        if getattr(sys, "frozen", False):
            project_root = os.path.abspath(os.path.join(os.path.dirname(sys.executable), ".."))
        else:
            project_root = os.path.dirname(os.path.abspath(__file__))
        return load_config(project_root)

    def save_main_config(self, config: dict) -> None:
        """บันทึก config ลง .codeguard.yaml ที่ project root (เทียบ gui.py)."""
        if getattr(sys, "frozen", False):
            project_root = os.path.abspath(os.path.join(os.path.dirname(sys.executable), ".."))
        else:
            project_root = os.path.dirname(os.path.abspath(__file__))
        config_path = os.path.join(project_root, ".codeguard.yaml")
        with open(config_path, "w", encoding="utf-8") as f:
            yaml.dump(config, f, allow_unicode=True, sort_keys=False)

    def reload_rules(self, config: dict | None = None) -> None:
        """โหลด rules ใหม่ (ใช้ config ที่ส่งมา หรือโหลดจากไฟล์) แล้วอัปเดต self.regex_rules, self.ast_rules."""
        if config is None:
            config = self.load_main_config()
        self.regex_rules, self.ast_rules = load_rules(config=config)

    def notify_history_changed(self) -> None:
        """เรียกเมื่อ history ของผลสแกนเปลี่ยน ให้ views ที่เกี่ยวข้องรีเฟรชแบบ real-time."""
        projects_view = self.views.get("projects")
        if hasattr(projects_view, "refresh_list"):
            projects_view.refresh_list()
        vuln_view = self.views.get("vulnerabilities")
        if hasattr(vuln_view, "refresh"):
            vuln_view.refresh()
        dashboard = self.views.get("dashboard")
        if hasattr(dashboard, "refresh_from_history"):
            dashboard.refresh_from_history()

    def open_scan_in_results(self, scan_data: dict) -> None:
        """ให้ ProjectsView เปิดผลสแกนใน ScanResultsView แล้วสลับไปแท็บ Scan Results."""
        scan_view = self.views.get("scan_results")
        if hasattr(scan_view, "load_from_scan_data"):
            scan_view.load_from_scan_data(scan_data)
        self.show_view("scan_results")

    def open_scan_in_results_by_id(self, scan_id: str) -> None:
        """ให้ DashboardView เปิดผลสแกนตาม scan_id ใน ScanResultsView."""
        data = load_scan(scan_id)
        if not data:
            messagebox.showerror(
                "เปิดผลสแกนไม่ได้",
                "ไม่พบข้อมูลผลสแกนหรือโหลดไม่ได้ รายการในประวัติอาจเสียหายหรือถูกลบแล้ว",
            )
            return
        self.open_scan_in_results(data)

    def open_vulnerabilities_with_filter(self, severity: str) -> None:
        """ให้ DashboardView เปิดหน้า Vulnerabilities พร้อม filter ตาม severity (High/Medium/Low)."""
        vuln_view = self.views.get("vulnerabilities")
        if hasattr(vuln_view, "set_filter"):
            vuln_view.set_filter(severity)
        self.show_view("vulnerabilities")

    def open_vulnerabilities_with_severity_and_file(self, severity: str, file_path: str) -> None:
        """ให้ ScanResultsView ดับเบิลคลิกแถวช่องโหว่ → เปิดหน้า Vulnerabilities และกรองตาม severity + ไฟล์นั้น"""
        vuln_view = self.views.get("vulnerabilities")
        if hasattr(vuln_view, "set_filters"):
            vuln_view.set_filters(severity, file_path)
        self.show_view("vulnerabilities")

    def open_vulnerabilities_with_severity_and_project(self, severity: str, project_name: str) -> None:
        """ให้ ScanResultsView กดช่อง High/Medium/Low ในสรุป → เปิดหน้าช่องโหว่กรองเฉพาะระดับนั้นของโปรเจกต์นั้น (เช่น High ของ buggy)"""
        vuln_view = self.views.get("vulnerabilities")
        if hasattr(vuln_view, "set_filter_by_severity_and_project"):
            vuln_view.set_filter_by_severity_and_project(severity, project_name)
        self.show_view("vulnerabilities")

    # ------------------------------------------------------------------ scanning helpers (sync for now)
    def _finalize_and_save_scan(
        self,
        project_name: str,
        scan_function_name: str,
        scan_args: tuple,
        scan_kwargs: dict,
        scan_data: dict,
        scan_id_to_overwrite: str | None = None,
    ) -> None:
        """เติมข้อมูล post-processing, save ลง history แล้วเปิดใน ScanResultsView."""
        results = scan_data.get("results", [])
        scanned_content = scan_data.get("scanned_content", {})

        scan_data["security_score"] = calculate_risk_score(results)
        scan_data["safe_files"] = get_safe_files(scanned_content, results)
        scan_data["summary"] = build_scan_summary(results)

        save_scan(
            project_name,
            scan_data,
            scan_function_name,
            scan_args,
            scan_kwargs,
            scan_id_to_overwrite=scan_id_to_overwrite,
        )
        # แจ้งให้ views อื่น ๆ รีเฟรช history (Projects / Vulnerabilities / Dashboard)
        self.notify_history_changed()

        self.open_scan_in_results(scan_data)

    def _prepare_scan_for_mode(self, mode: str):
        """
        เตรียม (project_name, args, kwargs, func_name, scan_function) ตามโหมด dir/file/github.
        คืน None ถ้าผู้ใช้ยกเลิกหรือโหมดไม่รู้จัก (แสดง warning เองในกรณีโหมดไม่รู้จัก).
        """
        if mode == "dir":
            directory = filedialog.askdirectory(title="เลือกโฟลเดอร์ที่จะสแกน")
            if not directory:
                return None
            default_name = os.path.basename(directory.rstrip("\\/")) or "project"
            project_name = _prompt_project_name(default_name)
            if not project_name:
                return None
            return (project_name, (directory, self.regex_rules, self.ast_rules), {}, "scan_directory", scan_directory)

        if mode == "file":
            file_path = filedialog.askopenfilename(title="เลือกไฟล์ที่จะสแกน")
            if not file_path:
                return None
            default_name = os.path.basename(file_path) or "project"
            project_name = _prompt_project_name(default_name)
            if not project_name:
                return None
            return (project_name, (file_path, self.regex_rules, self.ast_rules), {}, "scan_project", scan_project)

        if mode == "github":
            repo_url = simpledialog.askstring(
                "สแกนจาก GitHub",
                "ใส่ URL ของ repository (เช่น https://github.com/user/repo):",
            )
            if not repo_url:
                return None
            repo_url = repo_url.strip()
            default_name = repo_url.rstrip("/").split("/")[-1] or "repo"
            project_name = _prompt_project_name(default_name)
            if not project_name:
                return None
            return (project_name, (repo_url, self.regex_rules, self.ast_rules), {}, "clone_and_scan", clone_and_scan)

        messagebox.showwarning(
            "ตัวเลือกไม่ถูกต้อง",
            "กรุณาเลือก: dir, file หรือ github",
        )
        return None

    def start_new_directory_scan(self) -> None:
        """
        เริ่ม New Scan แบบ synchronous:
        ให้ผู้ใช้เลือกโหมด (Directory / File / GitHub) แล้วถามชื่อโปรเจกต์ รันสแกน และบันทึกผล
        """
        dialog = NewScanDialog(self)
        mode = (dialog.result or "").strip().lower()
        if not mode:
            return

        prep = self._prepare_scan_for_mode(mode)
        if prep is None:
            return
        project_name, args, kwargs, func_name, scan_function = prep

        self.status_label.config(text=f"กำลังสแกน '{project_name}'...")
        self.config(cursor="watch")
        self.update_idletasks()

        try:
            scan_data = scan_function(*args, **kwargs)
        except Exception as e:
            messagebox.showerror("สแกนล้มเหลว", _format_scan_error(str(e)))
            return
        finally:
            self.config(cursor="")

        error_text = None
        if isinstance(scan_data, dict):
            scanned_content = scan_data.get("scanned_content", {})
            if isinstance(scanned_content, dict) and "error" in scanned_content:
                error_text = scanned_content.get("error")

        if error_text:
            messagebox.showerror("สแกนล้มเหลว", _format_scan_error(str(error_text)))
            self.status_label.config(text="พร้อม")
            return

        self._finalize_and_save_scan(project_name, func_name, args, kwargs, scan_data)
        self.status_label.config(text="พร้อม")
        messagebox.showinfo("สแกนเสร็จสิ้น", f"การสแกน '{project_name}' เสร็จสมบูรณ์แล้ว")

    def rescan_scan(self, scan_id: str) -> None:
        """Re-scan จากผลสแกนใน history (รองรับ scan_project, scan_directory, clone_and_scan)."""
        scan_data = load_scan(scan_id)
        if not scan_data or "_metadata" not in scan_data:
            messagebox.showerror(
                "โหลดผลสแกนไม่ได้",
                "ข้อมูลผลสแกนหายหรือเสียหาย กรุณาสแกนใหม่",
            )
            return

        metadata = scan_data["_metadata"]
        func_name = metadata.get("scan_function_name")
        old_args = metadata.get("scan_args")
        kwargs = metadata.get("scan_kwargs", {}) or {}
        project_name = metadata.get("project_name")

        if not all([func_name, old_args, project_name]):
            messagebox.showerror(
                "ข้อมูลเมตาดาต้าไม่ครบ",
                "เมตาดาต้าของผลสแกนไม่ครบ กรุณาลบรายการนี้แล้วสแกนใหม่",
            )
            return

        func_map = {
            "scan_project": scan_project,
            "scan_directory": scan_directory,
            "clone_and_scan": clone_and_scan,
        }
        scan_function = func_map.get(func_name)
        if not scan_function:
            messagebox.showerror(
                "ไม่รองรับ",
                f"ไม่รู้จักฟังก์ชันสแกน '{func_name}' ไม่สามารถสแกนซ้ำรายการนี้ได้",
            )
            return

        target_path = old_args[0]
        new_args = (target_path, self.regex_rules, self.ast_rules)

        # (4.2) แสดงสถานะระหว่าง Re-scan
        self.status_label.config(text=f"กำลังสแกนซ้ำ '{project_name}'...")
        self.config(cursor="watch")
        self.update_idletasks()

        try:
            new_scan_data = scan_function(*new_args, **kwargs)
        except Exception as e:  # pragma: no cover - UI error
            messagebox.showerror("สแกนซ้ำล้มเหลว", _format_scan_error(str(e)))
            self.config(cursor="")
            self.status_label.config(text="พร้อม")
            return

        # ตรวจ error ที่อาจถูกส่งกลับมาใน scanned_content['error']
        error_text = None
        if isinstance(new_scan_data, dict):
            scanned_content = new_scan_data.get("scanned_content", {})
            if isinstance(scanned_content, dict) and "error" in scanned_content:
                error_text = scanned_content.get("error")

        if error_text:
            messagebox.showerror("สแกนซ้ำล้มเหลว", _format_scan_error(str(error_text)))
            self.config(cursor="")
            self.status_label.config(text="พร้อม")
            return

        self._finalize_and_save_scan(
            project_name,
            func_name,
            new_args,
            kwargs,
            new_scan_data,
            scan_id_to_overwrite=scan_id,
        )
        self.config(cursor="")
        self.status_label.config(text="พร้อม")
        messagebox.showinfo(
            "สแกนซ้ำเสร็จสิ้น",
            f"การสแกนซ้ำ '{project_name}' เสร็จสมบูรณ์แล้ว",
        )

def main() -> None:
    app = CodeGuardApp()
    app.mainloop()


if __name__ == "__main__":
    main()

