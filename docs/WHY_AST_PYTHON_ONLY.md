# ทำไม AST ถึงใช้กับ Python เท่านั้น

ใน CodeGuard การวิเคราะห์แบบ **AST (Abstract Syntax Tree)** ใช้ได้กับ **Python เท่านั้น** ในขณะที่ JavaScript และ Java ใช้ได้แค่ **Regex-based** เอกสารนี้อธิบายเหตุผลจากมุมเทคนิคและแนวทางขยายไปภาษาอื่นในอนาคต

---

## 1. เหตุผลหลัก: ใช้ Parser ของ Python โดยตรง

- ระบบใช้โมดูล **`ast`** ที่มากับตัวภาษา **Python เอง** (built-in)
  - ฟังก์ชัน **`ast.parse(content)`** รับเฉพาะ **ซอร์สโค้ด Python** แล้วคืนค่าเป็นต้นไม้โครงสร้าง (AST) ของ Python
  - โครงสร้าง node ที่ใช้ใน `_matches_ast_rule()` เป็นประเภทของ Python AST เช่น `ast.Call`, `ast.Import`, `ast.ImportFrom`, `ast.Name`, `ast.Attribute`
- ดังนั้นโดยการออกแบบของโค้ดปัจจุบัน **AST scan จึงทำได้เฉพาะกับไฟล์ที่เป็น Python** เท่านั้น

```python
# จาก scanner.py — ใช้ได้เฉพาะ Python
tree = ast.parse(content, filename=file_path)   # parse ได้แค่ Python
for node in ast.walk(tree):
    ...
```

- **JavaScript** และ **Java** ไม่ใช่ภาษา Python ฟังก์ชัน `ast.parse()` ของ Python ใช้ parse โค้ด JS/Java ไม่ได้ จึงไม่สามารถใช้โมดูล `ast` เดียวกันวิเคราะห์ได้

---

## 2. ภาษาอื่นต้องมี Parser แยก

เพื่อจะทำ AST-based detection สำหรับภาษาอื่น ต้องมี **parser ของภาษานั้น** แยกต่างหาก เช่น

| ภาษา      | ตัวอย่าง Parser / Library ที่ต้องใช้        | สถานะใน CodeGuard      |
|-----------|---------------------------------------------|--------------------------|
| Python    | โมดูล `ast` (built-in)                     | ใช้แล้ว                  |
| JavaScript| เช่น esprima, acorn, babel-parser           | ยังไม่ได้รวมเข้าโปรเจกต์ |
| Java      | เช่น javalang, JavaParser, ANTLR             | ยังไม่ได้รวมเข้าโปรเจกต์ |

- ตอนนี้โปรเจกต์ **ยังไม่ได้ติดตั้งหรือรวม library เหล่านี้** เข้ามา ดังนั้นในโค้ดจึงมีแค่การเช็ค `if file_language == "python"` แล้วค่อยเรียก `scan_file_with_ast()` — ไฟล์ `.js` และ `.java` จะไม่เข้า AST scan

---

## 3. สรุปเหตุผลที่ AST เป็น Python เท่านั้น

1. **ใช้ parser ที่มีอยู่แล้ว** — Python มีโมดูล `ast` ในตัว จึง implement AST scan สำหรับ Python ได้ทันทีโดยไม่ต้องเพิ่ม dependency
2. **โครงสร้าง rule ออกแบบให้ตรงกับ Python AST** — ฟิลด์ใน `ast_rules` (เช่น `type: Call`, `func_id`, `module_name`) ถูกแมปกับ node ของ Python โดยตรง
3. **JS/Java ต้องมี parser แยก** — ยังไม่ได้นำ parser ของ JS/Java มาใช้ในโปรเจกต์ จึงยังไม่มี AST สำหรับ 2 ภาษานี้

---

## 4. แนวทางขยายในอนาคต (Plugin-based Language System)

ในเอกสาร **ARCHITECTURE_PLUGIN_LANGUAGES.md** มีแนวทางให้แต่ละภาษาระบุ **`use_ast: true/false`** และผูกกับ parser ของภาษานั้นผ่าน **Language Registry**

- อนาคตถ้าต้องการ AST สำหรับ JavaScript หรือ Java ต้อง:
  1. เลือกและติดตั้ง parser ของภาษานั้น (เช่น esprima สำหรับ JS)
  2. แปลงผลลัพธ์เป็นโครงสร้างที่ใช้ match กับ rule ได้ (หรือออกแบบรูปแบบ rule ใหม่ต่อภาษา)
  3. ใน Scanner เรียก AST scan ตาม `file_language` และ config ของภาษานั้น (เช่น เรียก parser ของ JS เมื่อเป็นไฟล์ `.js`)

ดังนั้น **การที่ AST เป็น Python เท่านั้นเป็นข้อจำกัดจากการ implement ปัจจุบัน (ใช้ parser ของ Python อย่างเดียว)** ไม่ใช่ข้อจำกัดของแนวคิดสถาปัตยกรรม — สามารถขยายให้ภาษาอื่นมี AST ได้ถ้ามี parser และการเชื่อมกับ rule ชัดเจน
