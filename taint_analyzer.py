# taint_analyzer.py
"""
Taint-style analyzer: ตรวจสอบว่า data จาก User Input (source) ถูกส่งไปยัง
ฟังก์ชันอันตราย (sink) หรือไม่ โดยติดตามการไหลของข้อมูลผ่าน assignment (propagation).

แนวคิด: Source → Propagate → Sink
  - Source: จุดที่ได้ข้อมูลจาก user (เช่น request.args, input())
  - Propagate: ติดตามตัวแปรที่รับค่าจาก source ผ่านการ assign / ใช้ในนิพจน์
  - Sink: การเรียกฟังก์ชันอันตราย (XSS, SQLi, CmdInj) ที่รับ tainted data
"""

import re


class TaintAnalyzer:
    """
    วิเคราะห์ taint สำหรับ Python: ตรวจจับเส้นทางจาก user input ไปยัง sink อันตราย.
    ยังไม่ implement logic เต็ม — มีเฉพาะโครง method และ docstring อธิบายแนวคิด.
    """

    def __init__(self, rules=None):
        """
        Args:
            rules: optional list of taint rules (source_patterns, sink_patterns, severity, ...).
                   ถ้า None ใช้ default rules ภายใน.
        """
        self.rules = rules or []

    def analyze(self, code: str, file_path: str) -> list:
        """
        วิเคราะห์โค้ดหนึ่งไฟล์ หา findings ที่ข้อมูลจาก source ไปถึง sink.

        ขั้นตอน: split code เป็น lines → find_sources → propagate → find_sinks
        แล้วรวมผลลัพธ์เป็น list ของ finding (รูปแบบเดียวกับ scanner).

        Args:
            code: เนื้อหา source code (string).
            file_path: path ของไฟล์ (ใช้ใน report, เช่น relative path).

        Returns:
            list of dict แต่ละตัวเป็น finding เช่น:
            {
                "file_path": str,
                "line": int,
                "content": str,
                "issue": str,
                "severity": str,
                "id": str,
                ...
            }
        """
        lines = code.splitlines()
        tainted = self.find_sources(lines)
        tainted = self.propagate(lines, tainted)
        sink_findings = self.find_sinks(lines, file_path, tainted)
        findings = []
        for f in sink_findings:
            line_no = f["line_number"]
            content = lines[line_no - 1].strip() if 1 <= line_no <= len(lines) else ""
            findings.append(
                {
                    "file_path": f["file_path"],
                    "line": f["line_number"],
                    "content": content,
                    "issue": f["description"],
                    "severity": f["severity"],
                    "id": "taint-sqli",
                }
            )
        return findings

    # -------------------------------------------------------------------------
    # Internal: Source detection
    # -------------------------------------------------------------------------

    # รูปแบบ RHS ที่ถือว่าเป็น user input (ใช้กับ find_sources)
    _SOURCE_RHS_PATTERNS = (
        "request.args",
        "request.form",
        "input(",
    )

    def find_sources(self, lines: list) -> set:
        """
        หาตัวแปรที่รับค่าจาก user input (tainted ตั้งแต่ต้น).

        ตรวจเฉพาะ assignment ที่ RHS มี:
          - request.args
          - request.form
          - input(

        Args:
            lines: list ของบรรทัดโค้ด (strings).

        Returns:
            set ของชื่อตัวแปรฝั่งซ้าย (LHS) ที่ถูก assign จาก source ข้างต้น.
        """
        tainted = set()
        # LHS: ตัวแปรตัวแรกก่อน = (รองรับ "  var = ..." หรือ "var=...")
        lhs_var_re = re.compile(r"^\s*(\w+)\s*=")
        for line in lines:
            if "=" not in line:
                continue
            idx = line.index("=")
            rhs = line[idx + 1 :]
            if not any(p in rhs for p in self._SOURCE_RHS_PATTERNS):
                continue
            match = lhs_var_re.match(line)
            if match:
                tainted.add(match.group(1))
        return tainted

    # -------------------------------------------------------------------------
    # Internal: Propagation
    # -------------------------------------------------------------------------

    def propagate(self, lines: list, tainted_vars: set) -> set:
        """
        ติดตาม taint ผ่าน assignment แบบ a = b หรือ a = b + c.

        ถ้า b หรือ c ใดตัวหนึ่งอยู่ใน tainted_vars → เพิ่ม a เข้า set.
        วนจนไม่มีตัวแปรใหม่เพิ่ม (fixed point).

        Args:
            lines: list ของบรรทัดโค้ด.
            tainted_vars: set ของชื่อตัวแปรที่ tainted ตั้งแต่ต้น (จาก find_sources).

        Returns:
            set ที่อัปเดตแล้ว (มี a เพิ่มถ้า a รับค่าจากตัวแปรที่ tainted).
        """
        result = set(tainted_vars)
        lhs_re = re.compile(r"^\s*(\w+)\s*=")
        rhs_id_re = re.compile(r"\b([a-zA-Z_][a-zA-Z0-9_]*)\b")
        changed = True
        while changed:
            changed = False
            for line in lines:
                if "=" not in line:
                    continue
                match = lhs_re.match(line)
                if not match:
                    continue
                lhs_var = match.group(1)
                idx = line.index("=")
                rhs = line[idx + 1 :]
                rhs_ids = rhs_id_re.findall(rhs)
                if any(v in result for v in rhs_ids):
                    if lhs_var not in result:
                        result.add(lhs_var)
                        changed = True
        return result

    # -------------------------------------------------------------------------
    # Internal: Sink detection
    # -------------------------------------------------------------------------

    def _extract_first_arg_execute(self, line: str) -> str | None:
        """ดึงข้อความของ argument ตัวแรกของ cursor.execute(...) ในบรรทัด."""
        idx = line.find("cursor.execute(")
        if idx == -1:
            return None
        start = idx + len("cursor.execute(")
        depth = 1
        i = start
        in_string = None
        n = len(line)
        while i < n:
            c = line[i]
            if in_string:
                if c == in_string and (i == 0 or line[i - 1] != "\\"):
                    in_string = None
                i += 1
                continue
            if c in "\"'":
                in_string = c
                i += 1
                continue
            if c == "(":
                depth += 1
            elif c == ")":
                depth -= 1
                if depth == 0:
                    return line[start:i].strip()
            elif c == "," and depth == 1:
                return line[start:i].strip()
            i += 1
        return None

    def find_sinks(
        self, lines: list, file_path: str, tainted_vars: set
    ) -> list[dict]:
        """
        ตรวจหา cursor.execute(...) ที่ argument ตัวแรกมีตัวแปรใน tainted_vars.

        ถ้าพบ ให้สร้าง finding ประเภท SQL Injection.

        Args:
            lines: list ของบรรทัดโค้ด.
            file_path: path ไฟล์ (ใส่ใน finding).
            tainted_vars: set ของชื่อตัวแปรที่ tainted (หลัง propagate).

        Returns:
            list ของ finding dict แต่ละตัวมี type, severity, file_path, line_number, description.
        """
        findings = []
        rhs_id_re = re.compile(r"\b([a-zA-Z_][a-zA-Z0-9_]*)\b")
        for line_no, line in enumerate(lines, start=1):
            first_arg = self._extract_first_arg_execute(line)
            if first_arg is None:
                continue
            ids_in_arg = rhs_id_re.findall(first_arg)
            if not any(v in tainted_vars for v in ids_in_arg):
                continue
            findings.append(
                {
                    "type": "SQL Injection",
                    "severity": "High",
                    "file_path": file_path,
                    "line_number": line_no,
                    "description": "User input may reach cursor.execute() (SQL Injection risk). Use parameterized queries.",
                }
            )
        return findings
