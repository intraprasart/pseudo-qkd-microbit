# ไฟล์พิมพ์ 3D — ชุดสาธิต Pseudo-QKD v2

**ตัวเลข `_xN` ท้ายชื่อไฟล์ = จำนวนที่ต้องพิมพ์** (เช่น `wheel_72t_x2.stl` = พิมพ์ 2 ชิ้น)

> ✅ **อัปเดตตามผลทดสอบจริง 26 ก.ค. 2569:** รูเพลาเฟือง pinion ทุกไฟล์ปรับเป็นระดับ **S (เผื่อ 0.20)**
> ตามผลคูปอง test_dshaft ที่วัดว่า "แน่นพอดี" กับมอเตอร์จริง — Ø4.20 / ด้านแบน 3.70

## เลือกชุดที่จะพิมพ์

| | 📁 `standard_set_AB/` | 📁 `eve_addon_set/` |
|---|---|---|
| คือ | **ชุดมาตรฐาน Alice + Bob** ใช้สอนพื้นฐาน | **ชุดเสริมสถานีดักฟัง Eve** |
| ราง | 2 ท่อน = 300 มม. | +2 ท่อน (โมดูลในตัวเอง) |
| สถานี | เลเซอร์A · ล้อA · ล้อB · เซนเซอร์B | ล้อE1 · เซนเซอร์E · เลเซอร์E · ล้อE2 |
| **อยากได้ชุดที่มี Eve ครบ** | พิมพ์โฟลเดอร์นี้… | **…บวกโฟลเดอร์นี้** (รวมราง 4 ท่อน 600 มม.) |

โมดูล Eve เสียบแทรกกลางรางชุดมาตรฐานที่ข้อต่อ (ถอดหมุด → แยก → เสียบ → ใส่หมุด) โดยไม่ต้องขยับสถานี A/B

---
## 📁 standard_set_AB (STL 19 ไฟล์ → พิมพ์ 33 ชิ้น)

### 01_test_coupons — พิมพ์ก่อนทุกอย่าง อย่างละ 1
`test_dshaft_x1` (รูเพลา P/S/R) · `test_gear_pair_x1` (การขบ+จิ๊ก) · `test_lip_groove_x1` (bearing ในตัว) · `test_dovetail_x1` (ข้อต่อกล่อง)

### 02_wheel_station — สถานีวงล้อ A และ B
| ไฟล์ | ท่าวางพิมพ์ |
|---|---|
| `wheel_72t_x2` | หน้าล้อคว่ำลง |
| `plate_front_x2` / `plate_rear_x2` | นอนแบน |
| `pinion_18t_GM25_x2` | ฟันลง รูตั้งดิ่ง (bore S-fit แล้ว) |
| `motor_mount_x2` | คว่ำหน้าแปลนลง |
| `pinion_18t_BYJ_x2_spare` | สำรอง — เฉพาะถ้าใช้มอเตอร์ 28BYJ |

### 03_optic_cartridges
`optic_cartridge_A_x3` (ล้อ 2 + หน้าเลเซอร์ 1, ในไฟล์มีฐาน+แหวนครบ) · `optic_cartridge_C_x2` (เปล่า ไว้ฝึก) · `cart_align_jig_x1` · `optic_cartridge_B_x2_optional` (ต่อเมื่อมี half-wave plate)

### 04_box_rail
`box_body_window_x2` (ปากขึ้น — A และ B มี micro:bit ทั้งคู่) · `box_lid_rail_x2` (**ตะแคงข้าง + brim**) · `grommet_plug_x6`

### 05_laser_sensor
`laser_mount_x1` (คว่ำหน้าจานลง) · `sensor_mount_x1` (คว่ำหลังเพลทลง)

---
## 📁 eve_addon_set (STL 12 ไฟล์ → พิมพ์ 22 ชิ้น)

### 01_wheel_station — สถานีวงล้อ E1 และ E2
`wheel_72t_x2` · `plate_front_x2` · `plate_rear_x2` · `pinion_18t_GM25_x2` · `motor_mount_x2` (ท่าวางเหมือนชุดมาตรฐาน)

### 02_optic_cartridges
`optic_cartridge_A_x3` (ล้อ E1, E2 + หน้าเลเซอร์ Eve)

### 03_box_rail — รางโมดูล Eve 2 ท่อน
`box_body_window_x1` (ท่อนที่มี micro:bit ของ Eve) · `box_body_plain_x1` · `box_lid_rail_x2` (**ตะแคงข้าง + brim**) · `grommet_plug_x4`

### 04_laser_sensor
`laser_mount_x1` · `sensor_mount_x1`

---
## ค่าพิมพ์แนะนำ
- หัวฉีด 0.4 / ชั้น 0.2 / ผนัง ≥3 เส้น / infill 25–40% (เฟือง เพลท ล้อ ใช้ 40%)
- PLA หรือ PETG · snoot ของ sensor_mount แนะนำสีดำ/ด้าน
- เวลาโดยประมาณ: ชุดมาตรฐาน ~70 ชม. (เครื่องคลาสสิก) / ~25 ชม. (เครื่องเร็ว) · ชุด Eve เพิ่ม ~55/~20 ชม. · PLA รวมสองชุด ~1.6 กก.
- ทุกชิ้นไม่ต้องใช้ support เมื่อวางตามท่าที่ระบุ · ทุก STL ผ่านตรวจ manifold + จำลองประกอบแล้ว

## แหล่งไฟล์ต้นทาง
Render จาก `src/*.scad` (worktree) — พารามิเตอร์กลาง `src/params.scad`
(จุดรอวัดยืนยัน: `grep @VERIFY src/params.scad`) · ฮาร์ดแวร์ประกอบ: `BOM.md` · คู่มือประกอบ: `manual/hardware_v2_assembly.pdf`
