# CodeGuard — Software Architecture Document

**เอกสารสถาปัตยกรรมซอฟต์แวร์ระดับ Professional / Enterprise**  
จัดทำเพื่อใช้ประกอบการสอบโปรเจกต์จบ และการอ้างอิงทางเทคนิค

---

## 1. Vision ของระบบ

### 1.1 วิสัยทัศน์เชิงธุรกิจและเทคนิค

CodeGuard ถูกออกแบบเป็น **แพลตฟอร์มวิเคราะห์ความปลอดภัยซอร์สโค้ด (Static Application Security Testing — SAST)** ที่มุ่งเน้นการตรวจจับช่องโหว่ในขั้นตอนพัฒนา (Shift-Left Security) โดยไม่พึ่งพาการส่งโค้ดขึ้นระบบภายนอก (on-premise / air-gapped friendly) และรองรับการขยายภาษาการเขียนโปรแกรมและชุดกฎอย่างเป็นระบบ

วิสัยทัศน์หลักมีดังนี้:

- **มาตรฐานอุตสาหกรรม**: อ้างอิง OWASP Top 10 และแนวปฏิบัติด้านความปลอดภัยที่ใช้กันในองค์กร เพื่อให้ผลการสแกนสอดคล้องกับนโยบายความปลอดภัยและ Compliance
- **หลายภาษาและหลายรูปแบบการวิเคราะห์**: รองรับ **3 ภาษา ได้แก่ Python, JavaScript และ Java** และหลายกลไกการตรวจจับ (Regex-based, AST-based, Taint-style) ในสถาปัตยกรรมเดียวกัน
- **ขยายได้โดยไม่กระทบ Core**: การเพิ่มภาษาหรือชุดกฎใหม่ทำได้ผ่านการเพิ่มข้อมูล (config + rules) และในอนาคตผ่าน Plugin-based Language System โดยไม่ต้องแก้ไข core engine
- **ใช้งานได้ทั้งนักพัฒนาและองค์กร**: มีทั้ง GUI สำหรับการใช้งานแบบ interactive และ CLI สำหรับการรวมเข้ากับ CI/CD หรือสคริปต์อัตโนมัติ

### 1.2 เป้าหมายเชิงคุณภาพ (Quality Attributes)

| คุณลักษณะ | เป้าหมาย |
|-----------|----------|
| **Maintainability** | แยก Layer และ Component ชัดเจน กฎและ config อยู่ภายนอก core; การเพิ่มภาษา/กฎไม่ต้องแก้โค้ดหลัก |
| **Extensibility** | รองรับการเพิ่มภาษาและชุดกฎผ่าน Plugin-based Language System; เตรียมขยาย AST ต่อภาษา |
| **Performance** | การสแกนแบบขนาน (multi-thread ต่อไฟล์) เพื่อลดเวลาเมื่อโปรเจกต์มีขนาดใหญ่ |
| **Usability** | GUI แบบ Dashboard รองรับ Dashboard, Projects, Scan Results, Vulnerabilities, Rules, Reports, Settings |
| **Deployability** | รันบนเครื่องผู้ใช้ได้ (on-premise); รองรับการ build เป็น standalone executable (PyInstaller) และการเรียกจาก CLI |

---

## 2. Architectural Design — Layers และ Components

### 2.1 สถาปัตยกรรมแบบ Layered

CodeGuard ใช้สถาปัตยกรรมแบบ **Layered Architecture** โดยแบ่งความรับผิดชอบเป็นชั้นต่างๆ ดังนี้

```
┌─────────────────────────────────────────────────────────────────────────────┐
│  PRESENTATION LAYER                                                          │
│  (app.py, run_gui.py, ui/*)                                                  │
│  • CodeGuardApp, Sidebar, DashboardView, ProjectsView, ScanResultsView,      │
│    VulnerabilitiesView, RulesView, ReportsView, SettingsView, NewScanDialog  │
└─────────────────────────────────────────────────────────────────────────────┘
                                        │
                                        ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  APPLICATION / ORCHESTRATION LAYER                                           │
│  (app.py orchestration, history_manager, report_exporter, github_scanner)    │
│  • Workflow: เริ่มสแกน → เรียก Scan Engine → Post-process → บันทึก/ส่งออก   │
│  • History Manager, Report Exporter, GitHub Scanner (clone + scan)            │
└─────────────────────────────────────────────────────────────────────────────┘
                                        │
                                        ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  DOMAIN / CORE LAYER                                                         │
│  (scanner.py, taint_analyzer.py)                                             │
│  • Scanner Engine: load_config, load_rules, scan_directory, scan_project,     │
│    _scan_single_file, scan_file_with_ast, calculate_risk_score,              │
│    get_safe_files, build_scan_summary                                        │
│  • Taint Analyzer: Source → Propagate → Sink                                │
└─────────────────────────────────────────────────────────────────────────────┘
                                        │
                                        ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│  DATA / CONFIGURATION LAYER                                                   │
│  (rules/*.yaml, .codeguard.yaml, history/*.json)                              │
│  • Rule definitions (regex_rules, ast_rules), Project config, Scan history   │
└─────────────────────────────────────────────────────────────────────────────┘
```

- **Presentation Layer**: รับผิดชอบเฉพาะการแสดงผลและปฏิสัมพันธ์กับผู้ใช้ (GUI) ไม่มี business logic โดยตรง; ส่งคำสั่งและพารามิเตอร์ลง Application Layer
- **Application / Orchestration Layer**: จัดการลำดับการทำงาน (orchestration) เช่น เริ่มสแกน เรียก Core สแกน Post-process ผล บันทึก history ส่งออกรายงาน หรือ clone repo แล้วสแกน
- **Domain / Core Layer**: เป็นหัวใจของระบบ ประกอบด้วย Scanner Engine (regex + AST) และ Taint Analyzer; ไม่ขึ้นกับ GUI หรือที่เก็บข้อมูลรูปแบบใดรูปแบบหนึ่ง
- **Data / Configuration Layer**: เก็บกฎ (YAML), การตั้งค่าโปรเจกต์ (.codeguard.yaml) และประวัติการสแกน (JSON) เป็นข้อมูลที่ Core และ Application อ่าน/เขียน

การสื่อสารระหว่างชั้นเป็นแบบ **top-down invocation**: ชั้นบนเรียกใช้ชั้นล่าง ไม่มีการอ้างอิงจาก Core กลับขึ้นไปยัง Presentation โดยตรง ทำให้ทดสอบ Core แยกจาก GUI ได้และนำ Core ไปใช้ใน CLI หรือ API ในอนาคตได้

### 2.2 Component View

ภายในแต่ละ Layer มี Component หลักดังนี้

| Component | Layer | หน้าที่หลัก |
|-----------|--------|--------------|
| **CodeGuardApp** | Presentation | จุดเข้าแอป, สร้าง Sidebar + Content Area, สร้าง Views ทั้งหมด, ผูกเหตุการณ์ (new scan, rescan, open result) |
| **Sidebar** | Presentation | เมนูนำทาง (Dashboard, Projects, Scan Results, Vulnerabilities, Rules, Reports, Settings) |
| **DashboardView** | Presentation | แสดงภาพรวม (security score, สรุปช่องโหว่, ลิงก์ไปยังผลสแกน/ช่องโหว่) |
| **ProjectsView** | Presentation | รายการประวัติการสแกน, ปุ่ม New Scan / Rescan, เปิดผลสแกนใน ScanResultsView |
| **ScanResultsView** | Presentation | แสดงผลการสแกน (ไฟล์ที่สแกน, findings ต่อไฟล์/บรรทัด) |
| **VulnerabilitiesView** | Presentation | แสดงช่องโหว่แบบรวม (filter ตาม severity) |
| **RulesView** | Presentation | แสดง/แก้ไข config (.codeguard.yaml), โหลด rules ใหม่ |
| **ReportsView** | Presentation | จัดการรายงาน (ส่งออก HTML ฯลฯ) |
| **NewScanDialog** | Presentation | เลือกโหมดสแกน (Directory / File / GitHub) |
| **History Manager** | Application | บันทึก/โหลดประวัติการสแกน (JSON), list_scans |
| **Report Exporter** | Application | ส่งออกรายงาน HTML จากผลสแกน |
| **GitHub Scanner** | Application | Clone repository ชั่วคราว, เรียก scan_directory, ลบ temp |
| **Scanner Engine** | Domain | load_config, load_rules, scan_directory, scan_project, regex + AST scan, risk score, summary |
| **Taint Analyzer** | Domain | วิเคราะห์การไหลของข้อมูล Source → Propagate → Sink (Python) |
| **Rules & Config** | Data | ไฟล์ YAML (rules), .codeguard.yaml, history/*.json |

### 2.3 Data Flow หลัก (High-level)

1. ผู้ใช้เลือก "New Scan" → เลือกโหมด (Directory / File / GitHub) และระบุ path หรือ URL  
2. Application Layer โหลด rules (จาก Scanner) และเรียก `scan_directory` / `scan_project` / `clone_and_scan`  
3. Core Layer อ่าน config จาก path เป้าหมาย, รวบรวมไฟล์ (กรอง extension และ language_filter), สแกนแต่ละไฟล์ด้วย regex_rules และ ast_rules (Python), รวมผล  
4. Application Layer คำนวณ security_score, safe_files, summary; บันทึกผ่าน History Manager; แสดงผลใน ScanResultsView และอัปเดต Dashboard / Vulnerabilities  
5. ผู้ใช้สามารถส่งออกรายงาน HTML หรือ Rescan จากประวัติได้

สถาปัตยกรรมนี้ทำให้ **Core (Scanner + Taint)** เป็นหน่วยที่ทดสอบและขยายได้อิสระ และการเพิ่ม UI หรือช่องทางเรียกใช้ (CLI/API) ไม่กระทบ logic การสแกน

---

## 3. เหตุผลที่เลือกใช้ Regex-based + Rule-based Scanning

### 3.1 การตัดสินใจเชิงสถาปัตยกรรม

CodeGuard ใช้กลยุทธ์ **Rule-based Detection** โดยมีสองกลไกหลัก: **Regex-based** (pattern matching บนข้อความบรรทัดต่อบรรทัด) และ **AST-based** (สำหรับ Python ในปัจจุบัน) ทั้งสองขับเคลื่อนโดยชุดกฎที่ประกาศใน YAML (id, pattern หรือ match criteria, severity, languages, recommendation) ไม่ได้ฝัง logic การตรวจจับในโค้ด

เหตุผลที่เลือกแนวทางนี้มีดังนี้

### 3.2 ข้อดีที่สอดคล้องกับความต้องการของระบบ

- **ความยืดหยุ่นและความสามารถในการบำรุงรักษา**: กฎ (rules) แยกออกจากโค้ด engine ชัดเจน การเพิ่ม/แก้/ปิดกฎทำได้โดยแก้ไฟล์ YAML หรือ config โดยไม่ต้อง release โค้ดใหม่ Security team หรือ Developer สามารถปรับชุดกฎตามนโยบายองค์กรหรือ OWASP ได้โดยไม่ต้องแตะ core
- **ความสอดคล้องกับมาตรฐาน**: การจัดกลุ่มกฎตาม OWASP Top 10 (เช่น A03 Injection, A02 Cryptographic Failures) ทำให้ผลการสแกนสื่อความหมายในบริบท Compliance และการรายงานต่อผู้บริหาร
- **การครอบคลุม 3 ภาษา**: Regex ใช้ได้กับทั้ง Python, JavaScript และ Java โดยแต่ละ rule ระบุ `languages:` เพื่อกรองว่าใช้กับไฟล์ภาษาอะไร AST เพิ่มความแม่นยำสำหรับ Python (เช่น การจับการ import โมดูลที่ไม่ปลอดภัย) โดยที่สถาปัตยกรรมเตรียมขยาย AST ต่อภาษาอื่นในอนาคต
- **ประสิทธิภาพและความเรียบง่าย**: Regex-based scanning มีต้นทุนต่อไฟล์ต่ำ รันได้เร็ว และ implement ไม่ซับซ้อน เมื่อรวมกับ parallel scanning (ThreadPoolExecutor) ทำให้สแกนโปรเจกต์ขนาดกลางได้ในเวลาที่ยอมรับได้
- **การลด False Negative ในจุดที่รู้จัก**: สำหรับ pattern ที่กำหนดชัดเจน (เช่น การใช้ `cursor.execute()` กับสตริงที่ต่อจากตัวแปร, การ assign ไปยัง `innerHTML`) rule-based approach ให้ผลที่ทำซ้ำได้และอธิบายได้

### 3.3 การอยู่ร่วมกับเทคนิคอื่น

- **AST-based**: ใช้เสริมสำหรับ Python เพื่อจับความเสี่ยงที่ regex จับยาก (เช่น โครงสร้างการเรียกฟังก์ชันหรือการ import) โดยยังคงใช้ rule เป็นตัวกำหนด “อะไรถือว่าอันตราย” (declarative)
- **Taint Analysis**: ใช้แนวคิด Source → Propagate → Sink เพื่อลด false positive บางส่วน (แจ้งเตือนเมื่อมีเส้นทางจาก user input ไปยัง sink จริง) โดยในปัจจุบัน implement เป็น component แยก (taint_analyzer.py) และสามารถรวมผลกับ regex/AST findings ใน pipeline เดียวกันได้

การเลือก Regex-based + Rule-based จึงเป็นการสมดุลระหว่าง **ความเร็ว ความยืดหยุ่น การบำรุงรักษา และการจัดมาตรฐาน** ซึ่งเหมาะสมกับทั้งการใช้งานในโปรเจกต์จบและแนวทางที่องค์กรสามารถนำไปขยายและบำรุงรักษาต่อได้

---

## 4. แนวทางการออกแบบให้รองรับการขยายภาษาในอนาคต (Plugin-based Language System)

### 4.1 ปัญหาของการ hardcode ภาษาในปัจจุบัน

ในเวอร์ชันปัจจุบัน ระบบรองรับ **3 ภาษา (Python, JavaScript, Java)** โดยระบุภาษาจาก extension แบบ hardcode (`.py` → python, `.js` → javascript, `.java` → java) และรายการ extension ถูกกระจายอยู่ในหลายจุด (scanner, _find_local_imports, GUI) การเพิ่มภาษใหม่ (เช่น TypeScript, Go, C#) ต้องแก้ไขไฟล์หลักหลายจุดและเพิ่ม branching ใน core ทำให้ไม่ scalable และเสี่ยงต่อ regression

### 4.2 เป้าหมายของ Plugin-based Language System

เอกสาร `ARCHITECTURE_PLUGIN_LANGUAGES.md` กำหนดแนวทางเปลี่ยนเป็น **Plugin-based Dynamic Language System** โดยมีเป้าหมายหลักดังนี้

- **เพิ่มภาษาใหม่โดยไม่แก้ core**: เพิ่มเฉพาะโฟลเดอร์ภายใต้ `languages/<language_id>/` พร้อม `config.yaml` และ `rules.yaml` โดยไม่ต้องแก้ `scanner.py` หรือ GUI
- **Extension → ภาษา แบบ dynamic**: สร้าง mapping จากนามสกุลไฟล์ไปยัง language id จาก config ของแต่ละภาษา ไม่ hardcode ในโค้ด
- **โหลด rules ต่อภาษาอัตโนมัติ**: Scanner โหลด rules จาก `languages/<id>/rules.yaml` ตามภาษาที่ผู้ใช้เลือก (หรือทั้งหมด) ไม่ผูกกับโฟลเดอร์ rules เดิมแบบ static
- **รองรับการขยาย AST ต่อภาษา**: แต่ละภาษาสามารถระบุ `use_ast: true/false` และในอนาคตผูกกับ parser ของภาษานั้นผ่าน Registry

### 4.3 โครงสร้างที่เสนอ

```
CodeGuard/
  languages/                    # รากของ plugin ภาษาทั้งหมด
    python/
      config.yaml               # name, id, extensions, use_ast
      rules.yaml                # regex_rules + ast_rules ของภาษานี้
    javascript/
      config.yaml
      rules.yaml
    java/
      config.yaml
      rules.yaml
    typescript/                 # ภาษาใหม่ — ไม่ต้องแก้ core
      config.yaml
      rules.yaml
  scanner.py                    # ใช้ Language Registry + logic generic
  rules/                        # (optional) fallback หรือ legacy
```

หลักการ: **หนึ่งโฟลเดอร์ = หนึ่งภาษา** ชื่อโฟลเดอร์ใช้เป็น **language id** และใช้ต่อใน language_filter และใน rule

### 4.4 Language Registry (ตัวกลาง)

แนะนำให้มี **Language Registry** ทำหน้าที่:

1. **Discovery**: สแกนโฟลเดอร์ `languages/` หา subdirectory ที่มี `config.yaml`
2. **โหลด config**: อ่าน `config.yaml` แต่ละภาษา (name, id, extensions, use_ast) แปลงเป็นโครงสร้างในหน่วยความจำ
3. **Extension → language id mapping**: รวม extensions จากทุก config สร้าง mapping path → language id
4. **รายการ supported_extensions และ language ids**: สำหรับกรองไฟล์และสำหรับ UI (checkbox / filter)

Scanner กลายเป็น **generic**: ไม่มีชื่อภาษาหรือ extension เฉพาะใน core จะถาม Registry ว่า path นี้เป็นภาษาอะไร และได้ config / rules มาจาก Registry เท่านั้น

### 4.5 ผลต่อ Scalability และ Maintainability

- **Scalable**: การเพิ่มภาษาคือการเพิ่มข้อมูล (โฟลเดอร์ + YAML) ไม่เพิ่ม branching ใน core
- **Maintainable**: ภาษาเดียวอยู่ที่เดียว (config + rules ในโฟลเดอร์เดียวกัน) ง่ายต่อการแก้และ review
- **Extensible**: เพิ่มฟิลด์ใน config (เช่น parser_module, encoding) ได้โดยไม่พังภาษาที่มีอยู่; อนาคตลงทะเบียน AST parser ต่อ language id ได้

การนำ Plugin-based Language System ไปใช้จะทำให้ CodeGuard มีคุณสมบัติเชิงสถาปัตยกรรมในระดับที่องค์กรสามารถขยายรองรับภาษาที่ใช้ภายในได้โดยไม่ต้องพึ่งพาการแก้ไข core engine

---

## 5. การพัฒนาในอนาคต (Future Development)

### 5.1 AST-based Detection ที่ขยายต่อภาษา

- **สถานะปัจจุบัน**: มี AST scanning สำหรับ Python เท่านั้น (ast.parse, ast_rules ใน YAML) ใช้จับการ import โมดูลที่ไม่ปลอดภัยและการเรียกฟังก์ชันที่อันตราย
- **แนวทางอนาคต**: ภายใต้ Plugin-based Language System แต่ละภาษาสามารถระบุ `use_ast: true` และผูกกับ parser ของภาษานั้น (เช่น TypeScript → parser ที่รองรับ TypeScript, Java → parser สำหรับ Java) ผ่าน Language Registry Scanner เรียก AST scan ตาม language id และ config โดย core ไม่ต้องรู้รายละเอียดของแต่ละ parser

ผลที่ได้: ลด false positive และเพิ่มความครอบคลุมสำหรับภาษาที่มีโครงสร้างซับซ้อน โดยยังคงรักษาแนวทาง rule-based (กฎประกาศใน YAML ต่อภาษา)

### 5.2 Taint Analysis แบบเต็มรูปแบบ

- **สถานะปัจจุบัน**: มี TaintAnalyzer สำหรับ Python (Source → Propagate → Sink) ใช้ regex-based propagation และ sink detection
- **แนวทางอนาคต**: รวม Taint findings เข้ากับ pipeline หลัก (แสดงในผลสแกนและรายงาน); ขยาย propagation ให้ละเอียดขึ้น (เช่น ผ่าน function call, attribute access); รองรับ source/sink มากขึ้นและกำหนดในรูปแบบ rule (YAML) เพื่อให้ Security team ปรับได้โดยไม่แก้โค้ด

### 5.3 การรวมกับ CI/CD และ API

- **CLI**: มี `main.py` สำหรับสแกนจาก command line (path ไปยังไฟล์หรือโฟลเดอร์) และ exit code ตาม severity threshold อนาคตสามารถเพิ่ม options (เช่น --format json, --output file, --language-filter) เพื่อให้ CI pipeline consume ผลได้โดยตรง
- **REST API / Headless mode**: แยก Core ออกเป็น service ที่รับ request (path หรือ source payload) คืนผลเป็น JSON เพื่อให้ IDE plugin หรือ CI server เรียกใช้แบบ headless
- **Quality Gate**: ใช้ security score และ severity threshold เป็น gate ใน pipeline (เช่น หยุดการ merge หรือแจ้งเตือนเมื่อ score ต่ำกว่าเกณฑ์)

### 5.4 นโยบายและ Compliance

- **Policy as Code**: ขยาย `.codeguard.yaml` ให้รองรับนโยบายระดับองค์กร (เช่น บังคับใช้ชุดกฎเฉพาะ, severity threshold ต่อโปรเจกต์)
- **รายงานสำหรับ Compliance**: รองรับการส่งออกรายงานในรูปแบบที่สอดคล้องกับ OWASP หรือมาตรฐานที่องค์กรใช้ (เช่น SARIF สำหรับ integration กับ GitHub Advanced Security หรือ tools อื่น)

การพัฒนาในอนาคตดังกล่าวจะยกระดับ CodeGuard จากเครื่องมือ SAST สำหรับนักพัฒนาไปสู่แพลตฟอร์มที่ใช้ในองค์กรได้อย่างเต็มรูปแบบ (Enterprise-ready)

---

## 6. การประยุกต์ใช้งานจริงในองค์กร

### 6.1 บริบทการใช้งาน

CodeGuard เหมาะกับการนำไปใช้ในองค์กรในลักษณะต่อไปนี้

- **On-premise / Air-gapped**: โค้ดไม่ต้องส่งออกนอกเครือข่ายองค์กร; สแกนรันบนเครื่องหรือเซิร์ฟเวอร์ภายในได้
- **Shift-Left Security**: ให้นักพัฒนาตรวจสอบความปลอดภัยก่อน commit หรือก่อน merge ลดค่าใช้จ่ายและความเสี่ยงที่เกิดจากช่องโหว่ที่พบในขั้นตอนหลัง
- **นโยบายความปลอดภัยและ Compliance**: ใช้ชุดกฎที่อ้างอิง OWASP Top 10 หรือปรับให้สอดคล้องกับนโยบายองค์กร; รายงานและ security score ใช้ประกอบการทบทวนและรายงานต่อผู้บริหาร

### 6.2 รูปแบบการ deploy ในองค์กร

| รูปแบบ | คำอธิบาย | เหมาะกับ |
|--------|----------|----------|
| **Desktop / Workstation** | ติดตั้ง GUI หรือ executable บนเครื่องนักพัฒนา ใช้สแกนโฟลเดอร์หรือโปรเจกต์ก่อน push | ทีมพัฒนาขนาดเล็ก–กลาง ที่ต้องการความรวดเร็วและไม่บังคับใช้ pipeline |
| **CLI ใน CI/CD** | เรียก `python main.py <path>` หรือ script ที่ build จาก main.py ใน pipeline (Jenkins, GitLab CI, GitHub Actions) ใช้ exit code และ output เป็น quality gate หรือรายงาน | การบังคับใช้การสแกนทุก commit/branch และการรายงานอัตโนมัติ |
| **Centralized Scan Server** | รัน Core เป็น service (หลังมี API) ให้ CI หรือเครื่องอื่นส่ง path หรือ repo URL มาสแกน แล้วรับผลเป็น JSON/HTML | องค์กรที่รวมการสแกนที่จุดเดียวและควบคุมนโยบายจากศูนย์ |
| **Build เป็น Executable** | ใช้ PyInstaller (run_gui.spec) build เป็น .exe หรือ binary ไม่ต้องติดตั้ง Python บนเครื่องผู้ใช้ | การแจกจ่ายให้ทีมที่ไม่ต้องการจัดการ environment |

### 6.3 การจัดทำนโยบายและกฎภายในองค์กร

- **ชุดกฎเฉพาะ**: ใช้ `rules_subdir` ใน `.codeguard.yaml` ชี้ไปยังโฟลเดอร์กฎที่ทีมความปลอดภัยจัดทำ (เช่น เลือกเฉพาะ OWASP ที่เกี่ยวข้อง หรือเพิ่มกฎเฉพาะโดเมน)
- **ปิดกฎหรือไฟล์กฎ**: ใช้ `disabled_rules` และ `disabled_rule_files` เพื่อลด false positive หรือปิดกฎที่ยังไม่พร้อมใช้
- **ยกเว้น path**: ใช้ `exclude_paths` เพื่อไม่สแกน generated code หรือ third-party ที่ไม่ควบคุม

### 6.4 การวัดผลและรายงาน

- **Security Score**: ใช้เป็น KPI หรือแนวโน้ม (trend) ต่อโปรเจกต์หรือต่อทีม
- **รายงาน HTML**: ส่งออกเพื่อแนบกับ ticket หรือเก็บในระบบ document สำหรับการ audit
- **ประวัติการสแกน**: เก็บใน history (JSON) เพื่อเปรียบเทียบผลระหว่างครั้ง และตรวจสอบว่าได้ทำการสแกนหลังแก้ไขแล้ว

โดยรวม CodeGuard สามารถประยุกต์ใช้ในองค์กรได้ทั้งในรูปแบบเครื่องมือบนเครื่องนักพัฒนา และในรูปแบบที่รวมเข้ากับ CI/CD และนโยบายความปลอดภัยขององค์กร เมื่อพัฒนาต่อตามแนวทางในหัวข้อ 5 (API, Policy as Code, รายงาน Compliance) จะยกระดับความพร้อมในการใช้งานระดับ Enterprise ได้อย่างชัดเจน

---

*เอกสารนี้จัดทำเพื่อใช้ประกอบการสอบโปรเจกต์จบ และการอ้างอิงทางเทคนิคของโปรเจกต์ CodeGuard — Static Application Security Testing (SAST) Platform.*
