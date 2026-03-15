# Taint Analysis ใน CodeGuard — อยู่ส่วนไหน และทำงานอย่างไร

ข้อความในสคริปต์นำเสนอระบุว่า:

> **Taint Analysis (การวิเคราะห์การไหลของข้อมูล)**: มีส่วนวิเคราะห์แบบ Taint เพื่อติดตามว่า ข้อมูลจากจุดที่ไม่น่าเชื่อถือ (Source) เช่น `request.args` หรือ `input()` ไหลไปถึงจุดอันตราย (Sink) เช่น การ execute SQL หรือแสดงผลโดยไม่ encode หรือไม่

เอกสารนี้อธิบายว่า **ส่วนนี้อยู่ที่ไหนในโปรเจกต์** และ **ทำงานอย่างไร**

---

## 1. อยู่ส่วนไหนในโปรเจกต์

### 1.1 ตำแหน่งในโค้ด

- **ไฟล์**: **`taint_analyzer.py`** (อยู่ระดับเดียวกับ `scanner.py` และ `app.py` ในโฟลเดอร์หลักของโปรเจกต์)
- **ชั้นสถาปัตยกรรม**: อยู่ใน **Domain / Core Layer** — เป็นหน่วยวิเคราะห์แยกจาก Scanner Engine (regex + AST) แต่อยู่ในชั้นเดียวกัน

```
CodeGuard/
  app.py
  scanner.py          ← สแกนหลัก (regex + AST)
  taint_analyzer.py   ← Taint Analysis (Source → Propagate → Sink)
  ...
```

### 1.2 การเชื่อมกับระบบสแกนหลัก

- **ตอนนี้**: ตัว **Scanner** (`scanner.py`) และ **GUI** (`app.py`) **ไม่ได้ import หรือเรียกใช้** `TaintAnalyzer`
- ดังนั้น **ผลจาก Taint Analysis ยังไม่ไปรวมกับผลสแกน** ที่แสดงใน Dashboard / Scan Results / รายงาน HTML
- สรุป: **มี component Taint Analysis ครบ (มีโค้ดทำงานได้)** แต่ **ยังไม่ได้ต่อเข้า pipeline สแกนหลัก** — ถ้าต้องการให้ผล Taint โผล่ใน GUI ต้องไปเรียก `TaintAnalyzer().analyze(...)` แล้ว merge ผลเข้ากับ `results` ใน scanner/app

---

## 2. Taint Analysis ทำอะไร (แนวคิด Source → Sink)

แนวคิดคือติดตามว่า **ข้อมูลจากจุดที่ไม่น่าเชื่อถือ (Source)** ไหลไปถึง **จุดอันตราย (Sink)** หรือไม่ ผ่านการ **กระจาย (Propagation)** ตามการ assign ตัวแปร

### 2.1 Source (จุดที่ได้ข้อมูลจากผู้ใช้)

- ใน `taint_analyzer.py` กำหนดเป็น pattern ฝั่งขวาของ assignment (RHS) ว่าเป็น “แหล่งที่ไม่น่าเชื่อถือ” ถ้ามีข้อความดังนี้:
  - **`request.args`** — ค่าจาก query string (เช่น Flask)
  - **`request.form`** — ค่าจาก form
  - **`input()`** — ค่าจากการพิมพ์ใน console
- วิธีทำ: ฟังก์ชัน **`find_sources(lines)`** ไล่แต่ละบรรทัด หา assignment ที่ RHS มี pattern ข้างต้น แล้วเก็บ **ชื่อตัวแปรฝั่งซ้าย (LHS)** ไว้ใน set `tainted` (ถือว่า “ตัวแปรนี้มีค่าไม่น่าเชื่อถือ”)

### 2.2 Propagation (การไหลของข้อมูล)

- ฟังก์ชัน **`propagate(lines, tainted)`** ติดตามว่า “ค่าที่ไม่น่าเชื่อถือ” ถูกส่งต่อไปที่ตัวแปรอื่นอย่างไร
- ตัวอย่างที่รองรับ (แบบง่าย):
  - `a = b` → ถ้า `b` อยู่ใน `tainted` แล้วเพิ่ม `a` เข้า `tainted`
  - `a = b + c` → ถ้า `b` หรือ `c` ตัวใดอยู่ใน `tainted` แล้วเพิ่ม `a`
- วนจนไม่มีตัวแปรใหม่เพิ่ม (fixed point) จึงได้ set ตัวแปรที่ “อาจมีค่าจาก user” ทั้งไฟล์

### 2.3 Sink (จุดอันตราย)

- ฟังก์ชัน **`find_sinks(lines, file_path, tainted_vars)`** ตรวจว่า **Sink** ถูกเรียกด้วยข้อมูลที่มาจากตัวแปรใน `tainted_vars` หรือไม่
- ที่ implement แล้ว: **`cursor.execute(...)`** — ถ้าอาร์กิวเมนต์ตัวแรกมีตัวแปรที่อยู่ใน `tainted_vars` ถือว่ามีความเสี่ยง **SQL Injection** และสร้าง finding
- ในโค้ดมี comment/docstring ว่าอนาคตจะรองรับ Sink อื่น เช่น XSS (mark_safe, ส่งไป response โดยไม่ escape), Command Injection (os.system, subprocess.run กับ shell=True) ฯลฯ

### 2.4 ขั้นตอนรวม (ใน `analyze(code, file_path)`)

1. แยกโค้ดเป็นบรรทัด → `lines`
2. **find_sources(lines)** → ได้ set ตัวแปรที่รับค่าจาก user
3. **propagate(lines, tainted)** → ขยาย set ตัวแปรที่ “ติด taint”
4. **find_sinks(lines, file_path, tainted)** → หาบรรทัดที่ Sink (เช่น `cursor.execute`) ใช้ตัวแปรที่ tainted
5. แปลงเป็น list of findings ในรูปแบบเดียวกับ scanner (file_path, line, content, issue, severity, id) แล้ว return

---

## 3. สรุปสั้นๆ

| หัวข้อ | คำอธิบาย |
|--------|-----------|
| **อยู่ส่วนไหน** | ไฟล์ **`taint_analyzer.py`** ในโฟลเดอร์หลัก (Domain/Core Layer) |
| **ทำอะไร** | วิเคราะห์การไหลของข้อมูล **Source → Propagate → Sink** (เช่น user input → ตัวแปร → cursor.execute) เพื่อลด false positive ที่ regex/AST อาจแจ้งเตือนแม้ไม่มีเส้นทางจาก user จริง |
| **รองรับภาษา** | ปัจจุบันออกแบบและ implement สำหรับ **Python** (Source/Sink เป็น pattern ของ Python) |
| **เชื่อมกับสแกนหลักหรือยัง** | **ยังไม่เชื่อม** — Scanner และ GUI ยังไม่เรียก TaintAnalyzer ดังนั้นผล Taint ยังไม่แสดงในผลสแกนหรือรายงาน; ถ้าต้องการให้โผล่ใน UI ต้องเพิ่มการเรียกและ merge ผลใน scanner หรือ app |

ถ้าต้องการอธิบายในงานนำเสนอหรือรายงาน สามารถบอกได้ว่า “มีส่วน Taint Analysis อยู่ใน `taint_analyzer.py` ทำงานตามแนวคิด Source → Propagate → Sink สำหรับ Python และเตรียมขยาย Sink อื่นในอนาคต แต่ผลยังไม่ได้รวมกับผลสแกนหลักใน GUI”
