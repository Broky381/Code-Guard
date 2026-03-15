# ข้อมูลแบบละเอียดสำหรับ Presentation โปรเจกต์ CodeGuard

เอกสารนี้นำไปใช้จัดทำสไลด์หรือสคริปต์นำเสนอได้โดยตรง แต่ละส่วนสามารถแยกเป็น 1–2 สไลด์

---

## ส่วนที่ 1: เปิดตัวและที่มา

### 1.1 ชื่อโปรเจกต์และคำอธิบายสั้น
- **ชื่อ**: CodeGuard
- **คำอธิบายหนึ่งบรรทัด**: เครื่องมือวิเคราะห์ความปลอดภัยของซอร์สโค้ดแบบสถิตย์ (SAST) ที่รันบนเครื่องผู้ใช้ รองรับหลายภาษา และอิงมาตรฐาน OWASP Top 10
- **กลุ่มผู้ใช้เป้าหมาย**: นักพัฒนาซอฟต์แวร์ และนักศึกษาด้านวิทยาการคอมพิวเตอร์/ความมั่นคงปลอดภัย

### 1.2 ปัญหาที่ต้องการแก้ (Problem Statement) — ละเอียด
- **ช่องโหว่ในซอร์สโค้ด**: ปัญหาเช่น SQL Injection, XSS, Command Injection, Hard-coded Secrets มักถูกเขียนลงในโค้ดโดยไม่ตั้งใจ และมักถูกพบในขั้นทดสอบหรือหลัง deploy ทำให้แก้ไขยาก ใช้เวลานาน และมีต้นทุนสูง
- **ข้อจำกัดของเครื่องมือ SAST ที่มีอยู่**:
  - เครื่องมือเชิงพาณิชย์: ราคาสูง หรือต้องผูกกับ CI/CD
  - เครื่องมือบน Cloud: ต้องส่งซอร์สโค้ดออกนอกเครื่อง ซึ่งไม่เหมาะกับข้อมูลที่เป็นความลับ
  - เครื่องมือบางตัว: รองรับภาษาเดียว หรือปรับกฎยาก
- **ความต้องการ**: เครื่องมือที่รันบนเครื่อง (on-premise) ไม่ส่งโค้ดออก รองรับหลายภาษา ปรับกฎได้ และอิงมาตรฐานที่ยอมรับ เช่น OWASP Top 10

### 1.3 วัตถุประสงค์ของโปรเจกต์ (สรุป 3–5 ข้อ)
1. พัฒนาเครื่องมือ SAST ที่รันบนเครื่องผู้ใช้ รองรับการสแกนจากโฟลเดอร์ ไฟล์เดี่ยว และ GitHub
2. ออกแบบระบบกฎ (Rules) ในรูปแบบ YAML จัดกลุ่มตาม OWASP Top 10 รองรับทั้ง Regex และ AST
3. พัฒนาระบบปลั๊กอินภาษา (Plugin-based Language) เพื่อเพิ่ม/ลบภาษาที่รองรับได้โดยไม่แก้ core
4. พัฒนา GUI แบบ Dashboard แสดงผลการสแกน ประวัติ และส่งออกรายงาน HTML
5. ประเมินการทำงานด้วยชุดทดสอบและ (ถ้ามี) ความเห็นจากผู้ใช้

---

## ส่วนที่ 2: แนวคิดและหลักการทำงาน

### 2.1 การตรวจจับช่องโหว่ (Detection Methods)
| วิธี | คำอธิบาย | ภาษาที่ใช้ |
|------|----------|------------|
| **Regex-based** | ตรวจทีละบรรทัดด้วย pattern ใน YAML ใช้ได้กับทุกภาษาที่ลงทะเบียน | Python, JavaScript, Java, TypeScript ฯลฯ |
| **AST-based** | ใช้ Abstract Syntax Tree วิเคราะห์โครงสร้างโค้ด ตรวจจับได้แม่นยำกว่า pattern ข้อความ | Python (โมดูล `ast`), Java (javalang) |
| **Taint Analysis** | ติดตามการไหลของข้อมูลจาก Source (เช่น `input()`, `request.args`) ไป Sink (เช่น `cursor.execute`) | Python (ใน `taint_analyzer.py`) |

### 2.2 OWASP Top 10 ที่เกี่ยวข้อง (สรุป)
- **A01 Broken Access Control**: Path traversal, IDOR
- **A02 Cryptographic Failures**: Hard-coded secrets, TLS verify=False, การ log ข้อมูลลับ
- **A03 Injection**: SQL Injection, XSS (innerHTML, document.write), Command Injection (os.system, Runtime.exec)
- **A04 Insecure Design**: Debug mode, endpoint ที่อาจขาด rate limiting
- **A05 Security Misconfiguration**: Debug=True, ALLOWED_HOSTS=*, CORS Allow-Origin *
- **A06 Vulnerable Components**: eval/exec, pickle.loads, yaml.load ไม่ปลอดภัย
- **A07–A10**: มีกฎตัวอย่างในโฟลเดอร์ `rules/owasp_top10/` (A07–A10)

### 2.3 ระบบปลั๊กอินภาษา (Language Plugin System)
- โฟลเดอร์: `languages/<id>/` เช่น `languages/python/`, `languages/javascript/`, `languages/java/`
- ในแต่ละภาษามี:
  - **config.yaml**: ชื่อภาษา, id, นามสกุลไฟล์ (.py, .js, .java), ใช้ AST หรือไม่
  - **rules.yaml**: รายการ regex rules, ast_rules, java_ast_rules
- ผู้ใช้เพิ่ม/ลบภาษาได้จากหน้า **Settings** โดยไม่ต้องแก้ไขโค้ดแกนกลาง

### 2.4 Workflow การสแกน (ขั้นตอนย่อ)
1. ผู้ใช้เลือกโหมด: สแกนโฟลเดอร์ / ไฟล์เดี่ยว / GitHub
2. ระบบโหลด `.codeguard.yaml` และกฎจาก `languages/` หรือ `rules/`
3. รวบรวมไฟล์ตามนามสกุลที่รองรับ (ข้าม path ที่อยู่ใน exclude_paths)
4. สแกนแต่ละไฟล์: Regex → AST (ถ้าเปิด) → (Taint ถ้ามี)
5. รวมผล → คำนวณ Security Score (100 − โทษตาม severity) → บันทึก history (JSON)
6. แสดงผลใน GUI และสามารถส่งออกรายงาน HTML

---

## ส่วนที่ 3: สถาปัตยกรรมและเทคโนโลยี

### 3.1 สถาปัตยกรรมแบบเลเยอร์ (สรุป)
| เลเยอร์ | องค์ประกอบหลัก |
|---------|-----------------|
| **Presentation** | tkinter + sv_ttk, Sidebar, DashboardView, ProjectsView, ScanResultsView, VulnerabilitiesView, RulesView, SettingsView, NewScanDialog |
| **Application** | app.py (orchestration), history_manager, report_exporter, github_scanner |
| **Domain / Core** | scanner.py (load_config, load_rules, scan_directory, scan_project, build_scan_summary), taint_analyzer, language_registry |
| **Data** | ไฟล์ YAML (rules, config), `.codeguard.yaml`, โฟลเดอร์ `history/` (JSON) |

### 3.2 เทคโนโลยีและเครื่องมือที่ใช้
- **ภาษา**: Python 3.11
- **GUI**: tkinter, sv_ttk (ธีมสวยงาม)
- **การวิเคราะห์**: Regex (re), AST (ast, javalang), Taint (โค้ดใน taint_analyzer.py)
- **ข้อมูล**: YAML (PyYAML), JSON (ประวัติการสแกน)
- **GitHub**: GitPython (clone repository)
- **Build .exe**: PyInstaller (ไฟล์ codeguard.spec)

### 3.3 โครงสร้างโฟลเดอร์โปรเจกต์ (สรุป)
- `app.py` — จุดเข้า GUI
- `main.py` — จุดเข้า CLI
- `scanner.py` — ตัวสแกนหลัก (load_rules, scan_directory, scan_project)
- `taint_analyzer.py` — Taint Analysis (Python)
- `language_registry.py` — จัดการภาษาจาก `languages/`
- `history_manager.py` — บันทึก/โหลดประวัติ (JSON)
- `report_exporter.py` — สร้างรายงาน HTML
- `github_scanner.py` — clone + สแกน
- `ui/` — หน้าต่างต่างๆ (sidebar, dashboard_view, projects_view, …)
- `rules/`, `rules/owasp_top10/` — กฎการตรวจสอบ
- `languages/python/`, `languages/javascript/`, `languages/java/` — ปลั๊กอินภาษา
- `test_samples/` — โปรเจกต์ตัวอย่างสำหรับทดสอบ (small_safe, small_vuln, mixed_project, large_mixed)
- `tests/run_automated_tests.py` — สคริปต์ทดสอบอัตโนมัติ

---

## ส่วนที่ 4: ฟีเจอร์หลักและส่วนติดต่อผู้ใช้ (GUI)

### 4.1 หน้าจอหลัก (สรุปแต่ละหน้า)
- **Dashboard**: ภาพรวมจำนวนช่องโหว่ โปรเจกต์ล่าสุด ลิงก์ไปผลสแกน/ช่องโหว่
- **Projects**: รายการประวัติการสแกน ปุ่ม New Scan, Rescan, Delete เปิดผลสแกน
- **Scan Results**: สรุป High/Medium/Low, คะแนนความปลอดภัย, ตารางช่องโหว่, code viewer, ปุ่ม Export Report
- **Vulnerabilities**: ช่องโหว่รวมทุกโปรเจกต์ กรองตาม severity/โปรเจกต์/ไฟล์
- **Rules**: เลือกโฟลเดอร์กฎ โหลด/แก้ไขกฎ Reload rules
- **Settings**: จัดการภาษา (เพิ่ม/ลบ ภาษา)

### 4.2 การสแกน (3 โหมด)
1. **Scan Directory**: เลือกโฟลเดอร์ → ตั้งชื่อโปรเจกต์ → สแกนทุกไฟล์ในโฟลเดอร์
2. **Scan Single File**: เลือกไฟล์ → ตั้งชื่อโปรเจกต์ → สแกนไฟล์นั้น (และตาม import ถ้าเป็น scan_project)
3. **Scan GitHub**: กรอก URL repo → ตั้งชื่อโปรเจกต์ → clone ชั่วคราว → สแกน → ลบโฟลเดอร์ชั่วคราว

### 4.3 การจัดการข้อผิดพลาด (Error Handling)
- URL GitHub ผิด / ไม่มี Git: แสดงข้อความแจ้งเตือนและแนวทางแก้ (ไม่ crash)
- Path ไม่พบ: แจ้งให้ตรวจสอบ path
- เปิดผลสแกนที่ไฟล์เสียหาย: แจ้งว่าโหลดไม่ได้

---

## ส่วนที่ 5: การทดสอบ

### 5.1 ประเภทการทดสอบที่ทำ
1. **Functional Test**: เปิด GUI, สแกนโฟลเดอร์/ไฟล์/GitHub, ดูประวัติ, ดูผล, Export Report, จัดการ Rules/Settings
2. **Rule Verification**: ใช้ชุดโค้ดตัวอย่าง (test_samples) ตรวจว่าแจ้งเตือนตรงกับที่ออกแบบ (SQL Injection, Hard-coded Secret, Debug Mode, โค้ดปลอดภัย)
3. **Negative Test**: URL ผิด, ไม่มี Git, โฟลเดอร์ว่าง, Export ไป path ผิด, เปิดประวัติเสีย
4. **Automated Test**: รันสคริปต์ `tests/run_automated_tests.py` ได้ผล Pass/Fail โดยไม่ต้องใช้ผู้ใช้จริง

### 5.2 ชุดข้อมูลทดสอบ (Test Data)
- `test_samples/small_safe` — โค้ดปลอดภัย (parameterized query, textContent, PreparedStatement)
- `test_samples/small_vuln` — โค้ดมีช่องโหว่ (SQL concatenation, innerHTML, Runtime.exec, hard-coded secret)
- `test_samples/mixed_project` — ผสม safe + vulnerable (debug=True, safe_utils, template.js)
- `test_samples/large_mixed` — โปรเจกต์ใหญ่หลายโฟลเดอร์ (src/py, src/js, src/java, …)

### 5.3 ผลการทดสอบ (สรุปสำหรับใส่สไลด์)
- ฟังก์ชันหลักทำงานได้ครบ (สแกน 3 โหมด, ประวัติ, Export Report, Rules, Settings)
- กฎตรวจพบช่องโหว่ตามที่ออกแบบในชุดตัวอย่าง (High/Medium)
- โค้ดปลอดภัยไม่เกิด false positive เกินสมเหตุสมผล
- Automated test ผ่านครบ 5 เคส (small_safe, small_vuln, mixed_project, large_mixed, export HTML)

---

## ส่วนที่ 6: จุดเด่นและข้อจำกัด

### 6.1 จุดเด่น
- รันบนเครื่อง (on-premise) ไม่ส่งโค้ดออก
- รองรับหลายภาษาแบบปลั๊กอิน
- กฎอิง OWASP Top 10 ปรับได้ผ่าน YAML
- มีทั้ง GUI และ CLI
- บันทึกประวัติและส่งออกรายงาน HTML ได้
- มีชุดทดสอบอัตโนมัติสำหรับตรวจสอบซ้ำ

### 6.2 ข้อจำกัด
- AST รองรับเต็มที่หลักๆ แค่ Python และ Java
- Taint Analysis ยังจำกัดกรณี (เช่น SQL Injection ผ่าน cursor.execute)
- กฎยังไม่ครอบคลุมทุกหมวด OWASP อย่างละเอียด
- การสแกนโปรเจกต์ใหญ่อาจใช้เวลา

### 6.3 ข้อเสนอแนะการพัฒนาต่อ
- ขยายกฎและ Taint Analysis ให้ครอบคลุมมากขึ้น
- เพิ่มคำแนะนำการแก้ไข (Remediation) ในรายงาน
- ผนวกกับ Git/CI/CD (สแกนอัตโนมัติเมื่อ commit/push)
- ปรับปรุงประสิทธิภาพ (parallel, cache)

---

## ส่วนที่ 7: Demo / สคริปต์สาธิต (สำหรับนำเสนอสด)

### 7.1 ลำดับแนะนำ (ประมาณ 5–7 นาที)
1. เปิดโปรแกรม CodeGuard → แสดง Dashboard และ Sidebar
2. ไปที่ Projects → กด New Scan → เลือก Directory → เลือกโฟลเดอร์ `test_samples/small_vuln` → ตั้งชื่อ "Demo-Vuln" → รอสแกน
3. แสดง Scan Results: สรุป High/Medium, ตารางช่องโหว่, คลิกดู code snippet
4. กด Export Report → เลือกที่เก็บไฟล์ → เปิดไฟล์ HTML ให้ดู
5. (ถ้ามีเวลา) ไปที่ Rules → แสดงโฟลเดอร์กฎ หรือไปที่ Settings → แสดงรายการภาษา

### 7.2 ประโยคสรุปสำหรับปิดการนำเสนอ
- "CodeGuard เป็นเครื่องมือ SAST ที่รันบนเครื่อง รองรับหลายภาษา และอิง OWASP Top 10 พัฒนาเพื่อให้นักพัฒนาและนักศึกษาตรวจสอบช่องโหว่ในซอร์สโค้ดได้ตั้งแต่ขั้นพัฒนา โดยมีทั้ง GUI ที่ใช้งานง่าย และชุดทดสอบอัตโนมัติสำหรับตรวจสอบความถูกต้องของระบบ"

---

*เอกสารนี้จัดทำเพื่อใช้ประกอบการนำเสนอโปรเจกต์ CodeGuard โดยสามารถนำแต่ละส่วนไปจัดเป็นสไลด์หรือใช้เป็นสคริปต์บรรยายได้โดยตรง*
