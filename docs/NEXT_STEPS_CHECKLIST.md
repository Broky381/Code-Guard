# สิ่งที่ต้องทำและพัฒนาต่อในโปรเจกต์ CodeGuard — คำแนะนำและเช็คลิสต์

เอกสารนี้รวบรวมสิ่งที่ควรทำและพัฒนาต่อจากสภาพโปรเจกต์ปัจจุบัน พร้อมเช็คลิสต์ให้ tick ตามความสำคัญและความเร่งด่วน

---

## สรุปภาพรวม

| กลุ่ม | เป้าหมายหลัก |
|--------|----------------|
| **การรวม Taint เข้า pipeline** | ให้ผลจาก Taint Analysis โผล่ในผลสแกนและรายงาน |
| **กฎและ OWASP** | ใช้ `disabled_rules` ได้จริง + เติม rule หมวด OWASP ที่ยังว่าง |
| **สถาปัตยกรรมภาษา** | นำ Plugin-based Language System มาทำจริง (Language Registry) |
| **คุณภาพและทดสอบ** | เพิ่ม unit test, ปรับ CLI ให้ใช้ใน CI ได้สะดวก |
| **Taint ให้ครบ** | ทำ method ที่ยัง NotImplementedError และขยาย Source/Sink |
| **ระดับองค์กร** | รายงาน SARIF, รองรับ severity_threshold ใน config |

---

## 1. การรวม Taint Analysis เข้า pipeline สแกนหลัก

**สถานะปัจจุบัน:** มี `taint_analyzer.py` ทำงานได้ แต่ Scanner และ GUI ไม่ได้เรียกใช้ ผล Taint จึงไม่แสดงในผลสแกนหรือรายงาน

- [ ] **1.1** ใน `scanner.py` (หรือจุดที่เรียก `_scan_single_file`) เพิ่มการเรียก `TaintAnalyzer` สำหรับไฟล์ Python หลัง regex/AST scan
- [ ] **1.2** Merge ผลจาก `TaintAnalyzer().analyze(...)` เข้ากับ `results` ที่คืนจาก `scan_directory` / `scan_project` (ระบุ id หรือ severity ให้แยกจาก regex/AST ได้ถ้าต้องการ)
- [ ] **1.3** ให้โหลด rules กับ config ใช้ path เดียวกับที่สแกน (เช่น ส่ง `base_path` ให้ TaintAnalyzer ถ้าต้องอ่าน config)
- [ ] **1.4** ทดสอบจาก GUI ว่าเมื่อสแกนโปรเจกต์ที่มีเส้นทาง Source → Sink (เช่น `input()` → ตัวแปร → `cursor.execute`) แล้วผล Taint โผล่ใน Scan Results / รายงาน HTML

---

## 2. กฎ (Rules) และ OWASP

### 2.1 ให้ `disabled_rules` ทำงานจริง

**สถานะปัจจุบัน:** ใน `.codeguard.yaml` มี `disabled_rules: []` แต่ใน `load_rules()` ไม่ได้กรอง rule ตาม list นี้ (กรองแค่ `disabled_rule_files` และ `disabled: true` ในตัว rule)

- [ ] **2.1.1** ใน `scanner.py` ฟังก์ชัน `load_rules()` อ่าน `config.get('disabled_rules', [])` แล้วไม่เพิ่ม rule ที่ `id` อยู่ใน list นั้นเข้า `regex_rules` / `ast_rules`
- [ ] **2.1.2** อัปเดตเอกสาร (เช่น RULES_AND_OWASP.md) ว่าสามารถปิดเป็นราย rule ด้วย `disabled_rules: [rule_id1, rule_id2]`

### 2.2 เติม rule หมวด OWASP ที่ยังว่าง

**สถานะปัจจุบัน:** A02, A03, A05 มี rule จริง; A01, A04, A06, A07, A08, A09, A10 ยังเป็น `rules: []`

- [ ] **2.2.1** เพิ่มอย่างน้อย 1–2 rules ใน A01 (Broken Access Control) ที่ตรวจได้ด้วย regex/pattern (เช่น การเช็ค role/permission แบบเสี่ยง)
- [ ] **2.2.2** เพิ่มอย่างน้อย 1–2 rules ใน A04 (Insecure Design) ถ้ามี pattern ที่นิยามได้
- [ ] **2.2.3** A06 (Vulnerable Components): พิจารณากฎที่เกี่ยวกับการอ้างอิง dependency ที่รู้จักว่าเสี่ยง (หรือเก็บเป็น placeholder + doc)
- [ ] **2.2.4** A07 (Identification and Authentication): เพิ่ม rule เกี่ยวกับ password hardcode, session ที่ไม่ปลอดภัย ฯลฯ ตามที่ overlap กับ A02 ได้
- [ ] **2.2.5** A08, A09, A10: เพิ่ม rule ที่ทำได้ด้วย regex/pattern หรือระบุไว้ใน doc ว่าเป็นข้อจำกัดของ SAST แบบ static

---

## 3. สถาปัตยกรรม Plugin-based Language System

**อ้างอิง:** `docs/ARCHITECTURE_PLUGIN_LANGUAGES.md` ขั้นตอนที่ 12

- [ ] **3.1** สร้างโมดูล/คลาส **Language Registry**: discovery โฟลเดอร์ `languages/`, โหลด `config.yaml` แต่ละภาษา, สร้าง extension → language id mapping และรายการ supported_extensions / language ids
- [ ] **3.2** ย้ายหรือคัดลอก rules ไปยัง `languages/python/`, `languages/javascript/`, `languages/java/` พร้อม `config.yaml` แต่ละภาษา (name, id, extensions, use_ast)
- [ ] **3.3** แก้ **Scanner** ให้ใช้ Registry แทน `_get_file_language()` และ tuple extensions แบบ hardcode; โหลด rules จาก `languages/<id>/rules.yaml` ตามภาษาที่เลือก
- [ ] **3.4** แก้ `_find_local_imports` ให้ใช้ `supported_extensions` จาก Registry
- [ ] **3.5** แก้ **GUI** (เช่น NewScanDialog / หน้าเลือกภาษา) ให้ดึงรายการภาษาจาก Registry แทน hardcode
- [ ] **3.6** กำหนด fallback เมื่อไม่มี `languages/` หรือโฟลเดอร์ว่าง (เช่น fallback ไปโฟลเดอร์ `rules/` เดิม) และทดสอบ
- [ ] **3.7** เพิ่มภาษาใหม่หนึ่งตัว (เช่น TypeScript) เป็นตัวอย่าง แล้วทดสอบ end-to-end

---

## 4. คุณภาพโค้ดและทดสอบ

- [ ] **4.1** เพิ่มชุด **unit test** (เช่น pytest) สำหรับ:
  - `load_config()`, `load_rules()` (รวมกรณี disabled_rule_files, exclude_paths)
  - `_scan_single_file()` หรือ `scan_file_with_ast()` ด้วย input/rule ชุดเล็ก
  - `calculate_risk_score()`, `build_scan_summary()`, `get_safe_files()`
- [ ] **4.2** ทดสอบ **TaintAnalyzer** แยก (find_sources, propagate, find_sinks) ด้วยโค้ดตัวอย่างที่รู้ผลลัพธ์
- [ ] **4.3** (ถ้ามีเวลา) ทดสอบ integration ระดับ scan_directory/scan_project กับโฟลเดอร์ทดสอบคงที่

### CLI ให้ใช้ใน CI ได้สะดวก

- [ ] **4.4** ใน `main.py` เพิ่ม option **`--format json`** (หรือ `--output result.json`) เพื่อส่งออกผลสแกนเป็น JSON สำหรับ pipeline
- [ ] **4.5** รองรับ **`--language-filter`** (หรือ `-l python,javascript`) ใน CLI ให้สอดคล้องกับ GUI
- [ ] **4.6** ตรวจว่า **`severity_threshold`** ใน `.codeguard.yaml` ถูกโหลดและใช้ใน `main.py` ครบ (ปัจจุบันมีใช้แล้ว ให้แน่ใจว่า path ที่ส่งเข้า `load_config(path_arg)` ถูกต้องเมื่อสแกนโฟลเดอร์)

---

## 5. Taint Analyzer ให้ครบและขยาย

**สถานะปัจจุบัน:** มี `NotImplementedError` ใน `_detect_sources`, `_propagate_taint` (หรือ method อื่นที่ยังไม่ implement) และ `_detect_sink_uses`; find_sources/propagate/find_sinks ทำงานได้สำหรับ Python แบบจำกัด

- [ ] **5.1** ตัดหรือ implement method ที่ยัง `raise NotImplementedError` ให้ไม่พังการเรียกใช้ (ถ้าไม่ใช้ path นั้น ให้ใช้ method ที่ implement แล้วหรือ stub ที่ return [])
- [ ] **5.2** ขยาย **Source patterns** (เช่น `request.GET`, `request.POST` สำหรับ Django, `os.environ.get` ถ้าต้องการ) ใน `_SOURCE_RHS_PATTERNS` หรือใน find_sources
- [ ] **5.3** ขยาย **Sink** นอกเหนือจาก `cursor.execute`: เช่น `os.system`, `subprocess.run(..., shell=True)` (Command Injection), การส่งไป response โดยไม่ escape (XSS) ตามที่ docstring ระบุ
- [ ] **5.4** (ถ้าต้องการ) รองรับการกำหนด source/sink จาก **rule (YAML)** แทน hardcode ในโค้ด เพื่อให้ Security team ปรับได้

---

## 6. การประยุกต์ระดับองค์กร (Enterprise)

- [ ] **6.1** รองรับการส่งออกรายงานรูปแบบ **SARIF** (หรือ JSON ที่ CI อ่านได้) เพื่อใช้กับ GitHub Advanced Security หรือ tools อื่น
- [ ] **6.2** ตรวจว่า **severity_threshold** ใน `.codeguard.yaml` ทำงานในทั้ง CLI และ (ถ้าต้องการ) ใน GUI เพื่อใช้เป็น quality gate
- [ ] **6.3** (ระยะยาว) พิจารณา headless API หรือ service ที่รับ path/repo URL แล้วคืนผลเป็น JSON สำหรับการสแกนจาก CI server

---

## 7. เช็คลิสต์สรุป (Tick ตามที่ทำเสร็จ)

คัดลอกไปใส่ในที่ที่ใช้จัดการงาน (Notion, Excel, ฯลฯ) แล้ว tick ได้

```
[ ] 1.1  รวม Taint เข้า scanner (เรียก TaintAnalyzer สำหรับ .py)
[ ] 1.2  Merge ผล Taint เข้า results
[ ] 1.3  โหลด config/base_path ให้ Taint
[ ] 1.4  ทดสอบจาก GUI ว่าเห็นผล Taint

[ ] 2.1.1  load_rules กรองตาม disabled_rules
[ ] 2.1.2  อัปเดตเอกสาร disabled_rules
[ ] 2.2.1  เพิ่ม rule A01
[ ] 2.2.2  เพิ่ม rule A04
[ ] 2.2.3  A06 rule หรือ placeholder
[ ] 2.2.4  เพิ่ม rule A07
[ ] 2.2.5  A08, A09, A10 rules หรือ doc

[ ] 3.1  Language Registry (discovery, config, extension mapping)
[ ] 3.2  ย้าย rules ไป languages/python|javascript|java
[ ] 3.3  Scanner ใช้ Registry + โหลด rules ต่อภาษา
[ ] 3.4  _find_local_imports ใช้ supported_extensions
[ ] 3.5  GUI ดึงภาษาจาก Registry
[ ] 3.6  Fallback ไม่มี languages/
[ ] 3.7  เพิ่มภาษา TypeScript ตัวอย่าง

[ ] 4.1  Unit test load_config, load_rules, scan, score/summary
[ ] 4.2  Unit test TaintAnalyzer
[ ] 4.3  Integration test scan_directory/scan_project
[ ] 4.4  CLI --format json / --output
[ ] 4.5  CLI --language-filter
[ ] 4.6  ตรวจ severity_threshold ใน main.py

[ ] 5.1  แก้/ตัด NotImplementedError ใน taint_analyzer
[ ] 5.2  ขยาย Source patterns
[ ] 5.3  ขยาย Sink (CmdInj, XSS)
[ ] 5.4  (Optional) Source/Sink จาก YAML rule

[ ] 6.1  ส่งออกรายงาน SARIF/JSON สำหรับ CI
[ ] 6.2  ตรวจ severity_threshold ใน config
[ ] 6.3  (Optional) Headless API / service
```

---

## ลำดับที่แนะนำ (ถ้าเรียงตามผลลัพธ์ที่เห็นได้เร็ว)

1. **รวม Taint เข้า pipeline (ข้อ 1)** — ผู้ใช้เห็นผล Taint ในผลสแกนทันที  
2. **disabled_rules ทำงาน (ข้อ 2.1)** — ใช้ config ได้ครบตามที่เอกสารบอก  
3. **Unit test พื้นฐาน (ข้อ 4.1, 4.2)** — ลด regression ตอนแก้โค้ด  
4. **CLI --format json / --output (ข้อ 4.4)** — ใช้ใน CI ได้  
5. **เติม rule OWASP (ข้อ 2.2)** — ครอบคลุม 10 หมวดมากขึ้น  
6. **Plugin-based Language System (ข้อ 3)** — ขยายภาษาต่อได้โดยไม่แก้ core  
7. **Taint ขยาย Source/Sink (ข้อ 5)** — ลด false negative และรองรับ Sink เพิ่ม  
8. **SARIF / Enterprise (ข้อ 6)** — ใช้ในองค์กรและ CI ขั้นสูง

---

*เอกสารนี้จัดทำจากสภาพโปรเจกต์ CodeGuard ปัจจุบัน และอ้างอิงจาก scanner, taint_analyzer, app, main, rules, และ docs ที่มีอยู่*
