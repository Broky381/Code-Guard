# รายงานการวิเคราะห์และคลีนโค้ด — CodeGuard

จัดทำตามเงื่อนไข: (ก) ลบอะไรที่ไหน (ข) แก้/จัดระเบียบอะไรที่ไหน (ค) จุดที่เสี่ยงหรือควรให้มนุษย์ตัดสินใจ

---

## (ก) แนะนำให้ลบ (โค้ดที่ไม่ได้ใช้ / ไม่มีที่อ้างอิง)

### 1. ไฟล์หรือโมดูลที่ไม่มีที่อ้างอิงจากแอปหลัก

| รายการ | ตำแหน่ง | หมายเหตุ |
|--------|---------|----------|
| **ui/reports_view.py** | ทั้งไฟล์ | หน้า "รายงาน" ถูกลบออกจาก sidebar แล้ว ไม่มีที่ import ReportsView ใน app.py — **ไม่มีที่เรียกใช้** ถ้าไม่วางแผนใช้ต่อแนะนำให้ลบ หรือเก็บไว้เป็น placeholder ก็ได้ (ให้มนุษย์ตัดสินใจ) |
| **run_gui.py** | ทั้งไฟล์ | เป็น entry point ของ **GUI เก่า** (gui.App) เท่านั้น แอปหลักใช้ `python app.py` (CodeGuardApp) — ถ้าตัดสินใจไม่ใช้ GUI เก่าอีก แนะนำให้ลบ run_gui.py (และอาจลบ gui.py ด้วย ดูข้อ 2) |

### 2. GUI เก่า (gui.py) — ให้มนุษย์ตัดสินใจ

| รายการ | ตำแหน่ง | หมายเหตุ |
|--------|---------|----------|
| **gui.py** | ทั้งไฟล์ (~690 บรรทัด) | ใช้เฉพาะเมื่อรัน `run_gui.py` มี THEME_COLORS, LanguageSelectionDialog, App, ResultView ฯลฯ **ซ้ำหน้าที่กับ app.py + ui/*** ถ้าต้องการเก็บไว้เป็น reference หรือ fallback ไว้ก่อนได้ ถ้าต้องการคลีนเต็มที่และไม่ใช้แล้ว — ลบทั้ง **gui.py** และ **run_gui.py** |

### 3. ฟังก์ชัน/เมธอดที่ไม่มีที่เรียกใช้ (dead code)

| รายการ | ตำแหน่ง | หมายเหตุ |
|--------|---------|----------|
| **_detect_sources** | taint_analyzer.py | เมธอดมีแค่ `raise NotImplementedError` ไม่มีที่เรียก — ใช้ find_sources แทน ลบได้หรือเก็บเป็น stub ไว้ขยายทีหลัง |
| **_propagate_taint** | taint_analyzer.py | เหมือนกัน `raise NotImplementedError` ไม่มีที่เรียก — ใช้ propagate แทน |
| **_detect_sink_uses** | taint_analyzer.py | เหมือนกัน ไม่มีที่เรียก — ใช้ find_sinks แทน |

### 4. Import ที่ไม่ใช้

| รายการ | ตำแหน่ง | หมายเหตุ |
|--------|---------|----------|
| **import tkinter as tk** | ui/theme.py | ไฟล์นี้ใช้แค่ THEME_COLORS กับ get_theme_colors() ไม่มีที่ใช้ tk — **ลบได้** |

(หมายเหตุ: app.py ใช้ทั้ง os และ sys — ไม่ต้องลบ)

### 5. Comment / โค้ดที่ comment ทิ้งไว้

| รายการ | ตำแหน่ง | หมายเหตุ |
|--------|---------|----------|
| **main.py บรรทัด 61** | ช่องว่างก่อน `#-----------------------------------------------------------------------------------------------------------------------------------------------------` | มี space เกินหนึ่งตัวก่อน comment — จัดรูปแบบเล็กน้อยได้ ไม่ใช่โค้ดที่ comment ทิ้ง |
| **scanner.py / language_registry.py / app.py** | เส้น `#----` หรือ `#----------------------------------------------------------------` | เป็น section separator ใช้จัดกลุ่มอ่าน — **ไม่จำเป็นต้องลบ** ถ้าต้องการโค้ดสั้นลงอาจลดความยาวเส้นหรือใช้รูปแบบเดียวทั้งโปรเจกต์ |

ไม่พบบล็อกโค้ดที่ถูก comment ทิ้งทั้งก้อนในไฟล์หลักของโปรเจกต์

---

## (ข) แนะนำให้แก้ / จัดระเบียบ (ส่วนที่รก หรือซ้ำ)

### 1. ลด duplication (โค้ดซ้ำ)

| รายการ | ตำแหน่ง | แนะนำ |
|--------|---------|--------|
| **_format_scan_error** | **app.py** (มี) และ **gui.py** (มี) | ข้อความและ logic คล้ายกัน — **ดึงไปอยู่ที่เดียว** เช่น ใน app.py เป็น `_format_scan_error` แล้วให้ gui.py (ถ้าเก็บไว้) import จาก app หรือสร้าง shared module เช่น `ui/errors.py` หรือ `utils/messages.py` แล้วทั้ง app.py และ gui.py เรียกจากนั้น |
| **THEME_COLORS** | **ui/theme.py** (มี) และ **gui.py** (มี ชุดแยก) | สี severity/code กำหนดซ้ำสองที่ — แอปหลักใช้ theme.py แล้ว ถ้าเก็บ gui.py ไว้ควรให้ gui.py ใช้ `from ui.theme import get_theme_colors` แทนการประกาศ THEME_COLORS เอง |

### 2. Logic ยาว / ควรแยกหรือตั้งชื่อให้สื่อความ

| รายการ | ตำแหน่ง | แนะนำ |
|--------|---------|--------|
| **start_new_directory_scan** | app.py | มี if/elif/else หลายโหมด (dir / file / github) และขั้นตอนซ้ำ (ถาม project_name, ตั้ง args/kwargs, เรียก scan) — **แยกเป็น helper** เช่น `_ask_project_name(default)`, `_run_scan_by_mode(mode, ...)` เพื่อให้เมธอดหลักสั้นลงและอ่าน flow ง่ายขึ้น |
| **load_rules** | scanner.py | มีหลาย branch (single file / plugin languages / fallback RULES_DIR) — อาจแยกเป็นฟังก์ชันย่อยเช่น `_load_rules_from_file(path)`, `_load_rules_from_languages(language_ids)`, `_load_rules_from_rules_dir(config)` แล้วให้ load_rules เป็นแค่ลำดับเรียกและ merge (ไม่บังคับ ถ้าต้องการคง structure เดิม) |

### 3. ค่าคงที่ / config กระจาย

| รายการ | ตำแหน่ง | แนะนำ |
|--------|---------|--------|
| **SEVERITY_LEVELS** | main.py | ใช้เฉพาะใน main.py สำหรับ threshold — โอกาสซ้ำกับที่อื่นต่ำ ถ้าอนาคตมีที่ใช้ severity level อีก แนะนำย้ายไปที่กลาง เช่น scanner.py หรือ constants.py |
| **SEVERITY_PENALTIES** | scanner.py | ใช้ใน calculate_risk_score / build_scan_summary — อยู่ที่เดียวแล้ว เหมาะสมแล้ว |

### 4. การตั้งชื่อให้สอดคล้อง

| รายการ | ตำแหน่ง | แนะนำ |
|--------|---------|--------|
| **Dashboard: Low ใช้ severity_safe** | ui/dashboard_view.py บรรทัด ~152 | `lbl_low` ใช้ `c["severity_safe"]` — ถ้าตั้งใจให้ “ต่ำ” ใช้สีเดียวกับ “ปลอดภัย” ก็สอดคล้องกับความต้องการเดิม (ให้ Low ดูปลอดภัย) ถ้าต้องการให้ “ต่ำ” ใช้สี severity_low จาก theme ให้เปลี่ยนเป็น `c["severity_low"]` |

---

## (ค) จุดที่เสี่ยงหรือควรให้มนุษย์ตัดสินใจ

| # | รายการ | ความเสี่ยง / หมายเหตุ |
|---|--------|------------------------|
| 1 | **ลบ gui.py / run_gui.py** | มี entry point แยก (run_gui.py) และโค้ดเก่าครบ ต้อง **ยืนยันว่าไม่มีการใช้หรือสคริปต์อื่นเรียก** ก่อนลบ |
| 2 | **ลบ ui/reports_view.py** | ยังเป็น placeholder ถ้าอนาคตจะเอาเมนู “รายงาน” กลับมาอาจต้องมี view นี้ — **ถ้าตัดสินใจไม่ใช้แล้วค่อยลบ** |
| 3 | **ลบ stub ใน taint_analyzer (_detect_sources, _propagate_taint, _detect_sink_uses)** | เป็น stub สำหรับขยายทีหลัง ลบได้ถ้าต้องการโค้ดสั้น แต่ถ้าจะ implement แบบรับ code string ในอนาคตอาจใช้ชื่อนี้ — **ให้มนุษย์ตัดสินใจ** |
| 4 | **Refactor load_rules / start_new_directory_scan** | แยกฟังก์ชันย่อยอาจกระทบการ trace และการทดสอบ — ควร **ทำทีละขั้น และรันทดสอบ/สแกนจริงหลังแก้** |
| 5 | **config load ใน app (load_main_config / save_main_config)** | ใช้ getattr(sys, 'frozen') และ path หลายแบบ — ถ้าแก้ path logic ต้อง **ทดสอบทั้งโหมดรัน script และโหมด PyInstaller** |

---

## สรุปสั้น ๆ

- **ลบได้ชัดเจน (หลังตรวจแล้ว):** import tk ที่ไม่ใช้ใน ui/theme.py
- **ลบได้ถ้าตัดสินใจไม่ใช้ GUI เก่า:** run_gui.py และ gui.py (และลด duplication กับ app/theme ได้)
- **ลบหรือเก็บตามนโยบาย:** ui/reports_view.py, stub ใน taint_analyzer
- **จัดระเบียบแนะนำ:** รวม _format_scan_error และ THEME_COLORS ให้อยู่ที่เดียว, แยก logic ใน start_new_directory_scan และถ้าต้องการใน load_rules
- **ต้องให้มนุษย์ยืนยันก่อน:** การลบ gui.py/run_gui.py, การเปลี่ยน path/config ที่เกี่ยวกับ frozen/PyInstaller

---

*รายงานนี้จัดทำจากโครงสร้างและเนื้อหาในโปรเจกต์ CodeGuard ณ เวลาที่วิเคราะห์*
