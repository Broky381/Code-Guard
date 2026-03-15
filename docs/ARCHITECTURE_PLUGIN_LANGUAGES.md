# สถาปัตยกรรม: Plugin-based Dynamic Language System

เอกสารนี้อธิบายแนวทางการออกแบบใหม่สำหรับ CodeGuard — เปลี่ยนจากระบบตรวจจับภาษาที่ hardcode เป็นระบบโหลดภาษาจากโฟลเดอร์แบบ dynamic (plugin-based) โดยยังไม่ลงรายละเอียดการ implement เป็นโค้ดเต็มระบบ

---

## 1. ปัญหาของระบบปัจจุบัน

| ปัญหา | รายละเอียด |
|--------|-------------|
| **Hardcode นามสกุล** | ใน `scanner.py` มี tuple `(".py", ".js", ".java")` และฟังก์ชัน `_get_file_language()` ที่ if-else ตาม extension โดยตรง |
| **แก้หลายจุดเมื่อเพิ่มภาษา** | ต้องแก้: `_get_file_language`, รายการ `endswith(...)` ใน `scan_directory` / `scan_project`, `_find_local_imports`, และใน GUI รายการ checkbox ภาษา |
| **ไม่ scalable** | ทุกภาษาถูกผูกกับ core; การเพิ่ม TypeScript/Go/C# ต้องแตะไฟล์หลัก |
| **Rules แยกจากภาษาแบบ static** | โฟลเดอร์ `rules/` มีไฟล์แยกตามชื่อ (python_rules.yaml, java_rules.yaml) แต่ scanner โหลดจาก `rules_subdir` แบบรวม — การจับคู่ภาษากับ rule อยู่ที่ฟิลด์ `languages:` ใน rule ไม่ได้มาจาก “โฟลเดอร์ของภาษานั้น” โดยตรง |
| **AST ผูกกับ Python เท่านั้น** | การใช้ AST อยู่ใน scanner โดยตรง (ast.parse) ไม่มีแนวคิด “AST ต่อภาษา” |

---

## 2. เป้าหมายของสถาปัตยกรรมใหม่

- **เพิ่มภาษาใหม่โดยไม่แก้ `scanner.py`** — แค่เพิ่มโฟลเดอร์ภายใต้ `languages/<ชื่อภาษา>/` และใส่ `config.yaml` + `rules.yaml`
- **โหลด config และ rules ต่อภาษาอัตโนมัติ** — Scanner ค้นหาโฟลเดอร์ใน `languages/` แล้วโหลดทีละภาษา
- **Extension → ภาษา แบบ dynamic** — สร้าง mapping จากนามสกุลไฟล์ไปยังชื่อภาษาจาก config ของแต่ละภาษา ไม่ hardcode
- **รองรับการขยาย AST ต่อภาษา** — แต่ละภาษาสามารถระบุ `use_ast: true/false` และในอนาคตสามารถผูกกับ parser ของภาษานั้นได้

---

## 3. โครงสร้างโฟลเดอร์และไฟล์

```
CodeGuard/
  languages/                    # รากของ "plugin" ภาษาทั้งหมด
    python/
      config.yaml               # ชื่อภาษา, extensions, use_ast
      rules.yaml                # rules + ast_rules ของภาษานี้
    javascript/
      config.yaml
      rules.yaml
    java/
      config.yaml
      rules.yaml
    typescript/                 # ตัวอย่างภาษาใหม่ — ไม่ต้องแก้ core
      config.yaml
      rules.yaml
  scanner.py                    # ใช้เฉพาะ LanguageRegistry + logic generic
  rules/                        # (optional) เก็บ rule เดิมแบบรวม หรือเลิกใช้แล้วแต่ policy
```

หลักการ: **หนึ่งโฟลเดอร์ = หนึ่งภาษา** ชื่อโฟลเดอร์ใช้เป็น **language id** (เช่น `python`, `typescript`) ต้องไม่ซ้ำและใช้ต่อใน `language_filter` และใน rule.

---

## 4. รูปแบบ config.yaml ต่อภาษา

แต่ละภาษาใน `languages/<id>/config.yaml` ควรมีอย่างน้อย:

```yaml
# ตัวอย่าง languages/python/config.yaml
name: Python          # ชื่อแสดง (สำหรับ UI)
id: python            # ตัวระบุภาษา (สอดคล้องกับชื่อโฟลเดอร์) — อาจละได้ถ้าใช้ชื่อโฟลเดอร์เป็น id
extensions:           # รายการนามสกุลไฟล์ที่ถือว่าเป็นภาษานี้
  - .py
  - .pyw
use_ast: true         # ใช้ AST สำหรับภาษานี้หรือไม่ (ถ้า true ต้องมี parser รองรับในระบบ)
```

- **name**: ใช้แสดงใน UI (เช่น  dropdown / checkbox)
- **id**: ใช้ใน logic (filter, rule.languages) — แนะนำให้ตรงกับชื่อโฟลเดอร์
- **extensions**: ใช้สร้าง extension → language mapping และใช้กรองว่าไฟล์ไหนจะถูกสแกน
- **use_ast**: เตรียมสำหรับการเลือกเรียก AST parser ตามภาษา (ตอนนี้มีแค่ Python)

ในอนาคตอาจเพิ่มได้ เช่น `parser_module`, `encoding`, `exclude_patterns` ฯลฯ

---

## 5. Logic ของระบบใหม่ (Scanner + Registry)

### 5.1 ตัวกลาง: Language Registry

แนะนำให้มี **Language Registry** (อาจเป็นคลาสหรือโมดูลแยก) ทำหน้าที่:

1. **Discovery** — สแกนโฟลเดอร์ `languages/` หา subdirectory ทั้งหมดที่ถือว่าเป็น “ภาษา” (เช่น มี `config.yaml` ภายใน)
2. **โหลด config** — อ่าน `config.yaml` ของแต่ละโฟลเดอร์ แปลงเป็นโครงสร้างในหน่วยความจำ (dict หรือ dataclass)
3. **สร้าง extension → language id mapping** — จากทุก config รวมกัน: แต่ละ extension ใน `extensions` map ไปยัง `id` ของภาษานั้น  
   หมายเหตุ: ถ้า extension ซ้ำกันระหว่างสองภาษา (เช่น .ts อาจเป็น TypeScript หรือ legacy) ต้องมีนโยบายชัดเจน (เช่น ใครลงทะเบียนก่อนได้ก่อน หรือกำหนดลำดับความสำคัญใน config)
4. **รายการ extensions ที่สแกนได้ทั้งหมด** — union ของ extensions ทั้งหมด ใช้แทน tuple hardcode `(".py", ".js", ".java")`
5. **รายการภาษาทั้งหมด** — สำหรับ UI (checkbox / filter) และสำหรับตรวจว่า `language_filter` ถูกต้อง

ผลลัพธ์ที่ Scanner ต้องการจาก Registry:

- จาก path ไฟล์ → ได้ **language id** (หรือ "unknown" ถ้า extension ไม่อยู่ใน mapping)
- จาก language id → ได้ **config ของภาษานั้น** (อย่างน้อย `use_ast`)
- รายการ **supported_extensions** สำหรับกรองไฟล์
- รายการ **language ids** สำหรับ UI และ filter

### 5.2 โหลด Rules ต่อภาษา

แทนที่การโหลด rules จาก `RULES_DIR` (และ `rules_subdir`) แบบรวม:

- **Option A (แนะนำ): โหลดจากโฟลเดอร์ภาษาตามที่เปิดใช้**  
  - เมื่อผู้ใช้เลือก language_filter (หรือไม่เลือก = ใช้ทุกภาษา)  
  - สำหรับแต่ละภาษาใน filter โหลด `languages/<id>/rules.yaml`  
  - รวม regex_rules และ ast_rules จากทุกภาษาที่เลือก แล้วส่งเข้า scan logic เดิม (หรือ logic ที่รับ “rules ต่อภาษา” ดูด้านล่าง)

- **Option B: โหลด rules ทุกภาษาตั้งแต่ต้น**  
  - โหลดทุก `languages/*/rules.yaml`  
  - แต่ละ rule ที่โหลดมา กำหนด `languages: [<id>]` อัตโนมัติจากภาษาของโฟลเดอร์ (หรือให้ในไฟล์อยู่แล้ว)  
  - Scanner ยังใช้ `language_filter` + `file_language` เหมือนเดิม

ทั้งสองแบบทำให้ “การเพิ่มภาษา = เพิ่มโฟลเดอร์ + rules.yaml” โดยไม่แก้ scanner core (ไม่แก้ path หรือ if-else ตามภาษา).

### 5.3 การสแกนไฟล์ (Scanner)

- **เลือกไฟล์ที่จะสแกน**: ใช้รายการ `supported_extensions` จาก Registry แทน `(".py", ".js", ".java")` — ไฟล์ที่ลงท้ายด้วย extension ในรายการนี้เท่านั้นที่ถือว่า “รองรับ”
- **ระบุภาษาของไฟล์**: ใช้ mapping extension → language id จาก Registry (แทน `_get_file_language()` แบบ hardcode)
- **กรองตาม language_filter**: เหมือนเดิม — ถ้ามี `language_filter` และ `file_language` ไม่อยู่ในรายการ ให้ข้ามไฟล์นั้น
- **เลือก rules ที่ใช้กับไฟล์**: ใช้ regex_rules / ast_rules ที่โหลดมาสำหรับภาษานั้น (Option A) หรือใช้ชุดรวมแล้วกรองด้วย `rule.languages` (Option B)
- **AST**: ถ้า `config.use_ast` เป็น true และระบบมี parser สำหรับภาษานั้น (ตอนนี้มีแค่ Python) ให้เรียก AST scan; ถ้าไม่มี parser ยังคงใช้แค่ regex สำหรับภาษานั้น

ดังนั้น Scanner กลายเป็น “generic”: ไม่มีชื่อภาษาหรือ extension เฉพาะใน core มีแค่การถาม Registry ว่า path นี้เป็นภาษาอะไร และได้ extensions / config / rules มาจาก Registry เท่านั้น

### 5.4 การค้นหา import (project scan)

ฟังก์ชัน `_find_local_imports` ปัจจุบันลองนามสกุล `.py`, `.js`, `.java` — ควรเปลี่ยนเป็นใช้ **supported_extensions จาก Registry** แทน เพื่อให้การตาม import รองรับภาษาใหม่โดยอัตโนมัติ

---

## 6. UI (GUI / app)

- **รายการภาษา**: ไม่ hardcode `["python", "javascript", "java"]` — ให้ขอ **รายการ language ids (และ name)** จาก Language Registry แล้วสร้าง checkbox ตามนั้น
- **language_filter**: ยังส่งเป็น list ของ language id ไปที่ scan_directory / scan_project เหมือนเดิม

---

## 7. สรุป flow การทำงาน (High-level)

1. **เริ่มระบบ**  
   - โหลด Language Registry: สแกน `languages/`, อ่าน config แต่ละภาษา, สร้าง extension → id และรายการ extensions

2. **ผู้ใช้เลือกเป้าหมายสแกน + ภาษาที่ต้องการ (หรือทั้งหมด)**  
   - UI ได้รายการภาษาจาก Registry  
   - ส่ง language_filter ไปยัง Scanner

3. **โหลด rules**  
   - ตาม Option A หรือ B ด้านบน โหลด rules จาก `languages/<id>/rules.yaml` ตามภาษาที่ใช้

4. **รวบรวมไฟล์**  
   - เดินต้นไม้ไฟล์ (directory หรือตาม import)  
   - กรองเฉพาะไฟล์ที่ extension อยู่ใน supported_extensions  
   - กำหนด file_language จาก Registry ตาม extension  
   - กรองด้วย language_filter ถ้ามี

5. **สแกนแต่ละไฟล์**  
   - ใช้ regex_rules (และ ast_rules ถ้า use_ast และมี parser) ที่ตรงกับ file_language  
   - รวมผลเหมือนเดิม

6. **เพิ่มภาษาใหม่ในอนาคต**  
   - สร้างโฟลเดอร์ `languages/<new_lang>/`  
   - ใส่ `config.yaml` (name, id, extensions, use_ast) และ `rules.yaml`  
   - ไม่ต้องแก้ `scanner.py` หรือ GUI (ไม่ต้องเพิ่ม if/ชื่อภาษาใน core)

---

## 8. Scalable / Maintainable / Extensible อย่างไร

- **Scalable**
  - การเพิ่มภาษาคือการเพิ่มข้อมูล (โฟลเดอร์ + YAML) ไม่เพิ่ม branching ใน core
  - Scanner ประมวลผลกี่ภาษาก็ได้ตามที่ Registry ส่งมา
  - โหลด rules แยกต่อภาษา ลดความเสี่ยงไฟล์ rule ยักษ์ไฟล์เดียว

- **Maintainable**
  - ภาษาเดียวอยู่ที่เดียว: config + rules อยู่ในโฟลเดอร์เดียวกัน ง่ายต่อการแก้/รีวิว
  - Core (scanner, registry) ไม่ต้องรู้ชื่อภาษา — แก้/ขยายแค่ที่ Registry กับรูปแบบ config
  - ทดสอบภาษาหนึ่งโดยใช้แค่โฟลเดอร์ภาษานั้น + unit test ของ Registry/Scanner

- **Extensible**
  - เพิ่มฟิลด์ใน config.yaml (เช่น parser_module, encoding) ได้โดยไม่พังภาษาที่มีอยู่
  - อนาคตเพิ่ม AST ต่อภาษา: ลงทะเบียน parser ต่อ language id ใน Registry แล้ว Scanner เรียกตาม use_ast และ id
  - อาจขยายเป็น “plugin” ที่มีโค้ด (เช่น โมดูล parser) ชี้จาก config ก็ทำได้

---

## 9. ข้อดีของแนวทางนี้

- ไม่ต้องแก้ core เมื่อเพิ่มภาษา — แค่เพิ่มโฟลเดอร์และไฟล์ config/rules
- รายการภาษาและ extension มาจากข้อมูล ไม่ใช่จาก code — เปลี่ยน/ปิดใช้ภาษาได้โดยแก้หรือลบโฟลเดอร์
- แยกความรับผิดชอบชัด: ภาษาแต่ละตัวดูแล config และ rule เอง
- UI แสดงภาษาตาม Registry — ไม่ต้องแก้ GUI เมื่อเพิ่มภาษา
- พร้อมขยาย AST ต่อภาษาโดยไม่ทำให้ scanner ยุ่งกับรายละเอียดของแต่ละภาษา

---

## 10. ข้อเสีย / ความเสี่ยง

- **ความซับซ้อนเริ่มต้น**: ต้องมี Layer Registry และการโหลดหลาย config/rules — โครงสร้างซับซ้อนขึ้นเล็กน้อย
- **การย้าย rule เดิม**: ต้องย้ายหรือแบ่ง rule จาก `rules/*.yaml` ไปไว้ใน `languages/<id>/rules.yaml` และอาจต้องกำหนด `languages:` ให้ตรงกับ id
- **Extension ซ้ำกัน**: ถ้าสองภาษใช้ extension เดียวกัน (เช่น .ts) ต้องมีกฎว่าอย่างไหนมีสิทธิ — อาจใช้ลำดับโหลดหรือ priority ใน config
- **พฤติกรรมเมื่อไม่มีโฟลเดอร์ languages/**: ต้องกำหนด fallback (เช่น ไม่สแกนอะไร หรือโหลดจาก rules/ แบบเดิม) และเอกสารให้ชัด

---

## 11. ความท้าทายเมื่อจำนวนภาษามีมากขึ้น

- **Performance การโหลด**
  - ถ้าโหลด rules ทุกภาษาตั้งแต่ต้น (Option B) จำนวน rule จะเพิ่มตามจำนวนภาษา — อาจต้อง lazy load ต่อภาษาเมื่อถูกเลือกหรือเมื่อพบไฟล์ภาษานั้น
  - การสแกนโฟลเดอร์ `languages/` ครั้งเดียวตอนเริ่มต้นมักไม่เป็นปัญหา

- **ความสอดคล้องของ config**
  - ภาษามาก = โอกาสมี config.yaml พังรูปแบบหรือพิมพ์ผิด — ควรมี validation (schema) และข้อความ error ชัดเจนว่าโฟลเดอร์ไหนผิด

- **การทดสอบ**
  - ควรมีชุดทดสอบที่เพิ่ม/ลบโฟลเดอร์ภาษาจำลอง แล้วตรวจว่า extension mapping และการสแกนถูกต้อง
  - ภาษามากขึ้นควรมี smoke test ต่อภาษา (อย่างน้อยโหลด config + rules ได้และสแกนไฟล์ตัวอย่างหนึ่งไฟล์)

- **เอกสารและ naming**
  - ควรมีข้อกำหนดชัดเจนว่า language id ต้องเป็นอย่างไร (lowercase, ไม่มีช่องว่าง) และชื่อโฟลเดอร์ต้องตรงกับ id เพื่อไม่ให้สับสน

- **Version / compatibility**
  - รูปแบบ config.yaml อาจต้องมี version field เพื่อรองรับการเปลี่ยน schema ในอนาคตโดยไม่พังภาษาเก่า

---

## 12. ขั้นตอนการนำไปใช้ (แนะนำ)

1. ออกแบบและ implement **Language Registry** (discovery, load config, extension mapping, list languages).
2. ย้ายหรือคัดลอก rule เดิมไปยัง `languages/python/`, `languages/javascript/`, `languages/java/` พร้อม config.yaml แต่ละภาษา.
3. แก้ **Scanner** ให้ใช้ Registry แทน `_get_file_language` และ tuple extensions แบบ hardcode; ปรับการโหลด rules ให้มาจากโฟลเดอร์ภาษาตาม Registry (Option A หรือ B).
4. แก้ **_find_local_imports** ให้ใช้ supported_extensions จาก Registry.
5. แก้ **GUI** ให้ดึงรายการภาษาจาก Registry.
6. กำหนด fallback เมื่อไม่มี `languages/` หรือโฟลเดอร์ว่าง (และทดสอบ).
7. เพิ่มภาษาใหม่หนึ่งตัว (เช่น TypeScript) เป็นตัวอย่าง แล้วทดสอบ end-to-end.

เมื่อทำครบ สถาปัตยกรรมจะกลายเป็น **plugin-based dynamic language system** ที่เพิ่มภาษาใหม่ได้โดยไม่แก้ core และพร้อมขยายไปยัง AST ต่อภาษาในอนาคต
