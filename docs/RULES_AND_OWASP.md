# ระบบกฎ (Rules) และ OWASP Top 10 ใน CodeGuard

เอกสารนี้อธิบายว่าตัวสแกนอิง OWASP Top 10 อย่างไร กฎเพิ่ม/ลดได้อย่างไร และปัจจุบันครอบคลุม OWASP Top 10 ครบหรือแค่บางหมวด

---

## 1. ตัวสแกนอิง OWASP Top 10 ใช่ไหม?

**ใช่** — ภายใต้การตั้งค่าปัจจุบัน ตัวสแกนใช้ชุดกฎที่อ้างอิง **OWASP Top 10** เป็นหลัก

- ในไฟล์ **`.codeguard.yaml`** (ที่โฟลเดอร์โปรเจกต์หรือที่โปรเจกต์กำหนด) มีการตั้งค่า:
  - **`rules_subdir: owasp_top10`**  
  หมายความว่าให้โหลดกฎจากโฟลเดอร์ **`rules/owasp_top10/`** แทนโฟลเดอร์ `rules/` โดยตรง
- โฟลเดอร์ `rules/owasp_top10/` มีไฟล์ YAML หนึ่งไฟล์ต่อหนึ่งหมวดของ OWASP Top 10 (A01–A10)
- แต่ละ rule ในไฟล์เหล่านั้นมีฟิลด์ **`owasp_category`** ระบุว่าสังกัดหมวด OWASP ใด (เช่น `A03: Injection`)

ดังนั้น **เมื่อใช้ `rules_subdir: owasp_top10` ตัวสแกนจะอิงชุดกฎที่จัดกลุ่มตาม OWASP Top 10**  
ถ้าไม่ตั้ง `rules_subdir` หรือตั้งเป็นค่าอื่น ระบบจะโหลดจาก `rules/` และใช้ชุดกฎอื่น (เช่น python_rules.yaml, java_rules.yaml) แทน

---

## 2. Rule เพิ่มได้ ลดได้ อย่างไร?

ระบบออกแบบให้ **กฎเพิ่มได้และปิดได้** ในหลายระดับ

### 2.1 การปิดทั้งไฟล์กฎ (ปิดทั้งหมวด OWASP)

- ใช้ใน **`.codeguard.yaml`**:
  - **`disabled_rule_files`** — รายชื่อไฟล์ YAML ที่ไม่ให้โหลด
- ตัวอย่าง (ปิดหลายหมวด OWASP):
  ```yaml
  disabled_rule_files:
    - A01_broken_access_control.yaml
    - A04_insecure_design.yaml
    - A06_vulnerable_components.yaml
    - A07_identification_authentication_failures.yaml
    - A08_software_data_integrity_failures.yaml
    - A09_logging_monitoring_failures.yaml
    - A10_ssrf.yaml
  ```
- ผล: ไฟล์เหล่านี้จะไม่ถูกโหลดเข้าไปในตัวสแกน = **ปิดทั้งหมวดนั้นทั้งไฟล์**

### 2.2 การปิดเป็นราย rule (ในไฟล์ YAML)

- ในแต่ละ rule ในไฟล์ `.yaml` มีฟิลด์ **`disabled: true | false`**
- ถ้าใส่ **`disabled: true`** ตัวสแกนจะไม่นำ rule นั้นไปใช้ (มีการกรองใน `scan_directory` / `scan_project` ว่าใช้เฉพาะ rule ที่ `disabled` ไม่เป็น true)
- ผล: **ปิดได้เป็นราย rule** โดยไม่ต้องปิดทั้งไฟล์

### 2.3 การเพิ่มกฎ

- **เพิ่ม rule ในไฟล์เดิม**: เปิดไฟล์ใน `rules/owasp_top10/` (หรือ `rules/`) แล้วเพิ่มรายการใหม่ใน `rules:` หรือ `ast_rules:` ตามรูปแบบ YAML ที่มีอยู่
- **เพิ่มไฟล์กฎใหม่**: สร้างไฟล์ `.yaml` ใหม่ในโฟลเดอร์ที่ `rules_subdir` ชี้อยู่ (เช่น `rules/owasp_top10/`) ระบบจะโหลดไฟล์ `.yaml` ทั้งหมดในโฟลเดอร์นั้นโดยอัตโนมัติ
- **เพิ่มทั้งหมวด OWASP**: ถ้าต้องการเพิ่มหมวดใหม่ (หรือขยายจากหมวดที่มีอยู่แล้ว) เพิ่ม/แก้ไฟล์ใน `rules/owasp_top10/` ให้ตรงกับชื่อหมวด (เช่น A01–A10) ได้

สรุป: **Rule เพิ่มได้ (เพิ่มใน YAML / เพิ่มไฟล์) และลดได้ (ปิดทั้งไฟล์ผ่าน `disabled_rule_files` หรือปิดราย rule ผ่าน `disabled: true`)**

---

## 3. OWASP Top 10 ได้ทั้งหมดเลยไหม หรือได้แค่บางข้อ?

**มีไฟล์ครบ 10 หมวด (A01–A10)** แต่ **มี rule จริง (มี pattern ตรวจได้) แค่บางหมวด**

### 3.1 สถานะไฟล์ใน `rules/owasp_top10/`

| ไฟล์ | หมวด OWASP | สถานะ rule |
|------|------------|------------|
| A01_broken_access_control.yaml | A01: Broken Access Control | ยังไม่มี rule (rules: []) |
| A02_cryptographic_failures.yaml | A02: Cryptographic Failures | มี 5 rules (hardcoded secret/password, HTTP ไม่ใช้ TLS ฯลฯ) |
| A03_injection.yaml | A03: Injection | มี 4 rules (SQLi Python, XSS JavaScript/Java ฯลฯ) |
| A04_insecure_design.yaml | A04: Insecure Design | ยังไม่มี rule (rules: []) |
| A05_security_misconfiguration.yaml | A05: Security Misconfiguration | มี 1 rule (debug mode ฯลฯ) |
| A06_vulnerable_components.yaml | A06: Vulnerable and Outdated Components | ยังไม่มี rule (rules: []) |
| A07_identification_authentication_failures.yaml | A07: Identification and Authentication Failures | ยังไม่มี rule (rules: []) |
| A08_software_data_integrity_failures.yaml | A08: Software and Data Integrity Failures | ยังไม่มี rule (rules: []) |
| A09_logging_monitoring_failures.yaml | A09: Security Logging and Monitoring Failures | ยังไม่มี rule (rules: []) |
| A10_ssrf.yaml | A10: Server-Side Request Forgery (SSRF) | ยังไม่มี rule (rules: []) |

### 3.2 สรุป

- **ได้ครบ 10 หมวดในระดับ “ชื่อหมวด + ไฟล์”** — มีไฟล์ A01–A10 ครบ
- **ได้แค่บางข้อในระดับ “มี rule ตรวจได้”** — ปัจจุบันมี rule ที่ใช้งานได้จริงใน **3 หมวด** คือ  
  **A02 (Cryptographic Failures), A03 (Injection), A05 (Security Misconfiguration)**  
  ส่วน A01, A04, A06, A07, A08, A09, A10 ยังเป็นไฟล์เปล่าหรือมีเฉพาะโครง (ไม่มี rule ใน `rules:`)

ดังนั้นเวลาอธิบายสามารถบอกได้ว่า:

- ตัวสแกน **อิงหลัก OWASP Top 10** (โหลดจาก `rules/owasp_top10/` และแต่ละ rule ระบุ `owasp_category`)
- **Rule เพิ่มได้ ลดได้** — เพิ่มได้โดยแก้/เพิ่มไฟล์ YAML ลดได้โดย `disabled_rule_files` หรือ `disabled: true` ใน rule
- **OWASP Top 10 มีครบ 10 หมวดในโครงสร้าง** แต่ **มี rule ตรวจได้จริงแค่ 3 หมวด (A02, A03, A05)** หมวดอื่นสามารถเติม rule ในไฟล์ที่มีอยู่ได้ในอนาคต
