# hardware — การออกแบบฮาร์ดแวร์

เอกสารและไฟล์ต้นทางของฝั่งฮาร์ดแวร์: บอร์ดฐานประจำสถานี (carrier PCB),
ระบบจ่ายไฟ และสเปคงานพิมพ์ 3D

## โครงสร้าง

| ที่อยู่ | เนื้อหา |
|---|---|
| `pcb/` | ตัวสร้างผังบอร์ดและ netlist (Python) + ไฟล์ `.tex` ที่ถูกสร้างออกมา |
| `DESIGN_SPEC_QKD_v2.md` | สเปคงานกล<br>เฟือง 18T:72T, ระยะศูนย์กลาง, tolerance, homing ด้วย photo interrupter |
| `reference_photos/` | รูปถ่ายอุปกรณ์จริงพร้อมขนาดที่วัดเอง ใช้อ้างอิงตอนออกแบบชิ้นพิมพ์ |

เอกสารที่คอมไพล์แล้วอยู่ใน [`../docs/`](../docs/)

| ไฟล์ | เนื้อหา |
|---|---|
| `../docs/power_design.md` | งบกำลังไฟ, ผังจ่ายไฟรวม, วงจรสวิตช์ MOSFET, ลำดับเปิด-ปิดไฟ, จุดตรวจก่อนใช้งาน |
| `../docs/power_schematic.tex` / `.pdf` | ผังวงจรฉบับเต็ม (circuitikz) — P-channel MOSFET ฝั่งไฟบวก, L298N + encoder, ผังกราวด์ star, BOM, การระบายความร้อน |
| `../docs/carrier_pcb_manual.tex` / `.pdf` | คู่มือบอร์ดฐาน — ผังบอร์ด, BOM, ลำดับประกอบ, คอนเนกเตอร์, ขั้นตอนตรวจรับ, ตารางตำแหน่งอุปกรณ์, netlist |

## ผังบอร์ดสร้างจากสคริปต์ ไม่ได้วาดมือ

`pcb/layout.py` วางอุปกรณ์แล้วตรวจการชนกัน/ล้ำขอบ/ล้ำช่องโมดูลให้เอง
`pcb/netlist.py` ตรวจว่าทุกโหนดมีขาจริงรองรับ ไม่มีขาซ้ำสองเน็ต และไม่มีขาลอย

```bash
python3 hardware/pcb/layout.py     # -> layout.json  (พร้อมผลตรวจ)
python3 hardware/pcb/netlist.py    # -> board_tikz.tex, placement_rows.tex, netlist_rows.tex
```

ทั้งคู่ใช้พาธอิงจาก `__file__` จึงรันจากที่ไหนก็ได้
ไฟล์ `.tex` สามตัวที่ได้ถูก `\input` เข้าไปใน `../docs/carrier_pcb_manual.tex`

**แก้ผังบอร์ดที่ `layout.py` → รันสองสคริปต์ใหม่ → คอมไพล์คู่มือ** ตามลำดับนี้เสมอ

สรุปผังปัจจุบัน: บอร์ด 120 × 100 มม. วางอุปกรณ์ 52 จุด, 27 เน็ต, 91 ขาที่ต่อถึงกัน
กราวด์แยกเป็น PGND (ฝั่งมอเตอร์) กับ LGND (ฝั่ง micro:bit และเซนเซอร์)
เชื่อมกันที่ **จุดเดียว** คือขาลบของ C1 ที่พิกัด (41.5, 25.0)

## คอมไพล์เอกสาร

ต้องมีฟอนต์ **TH Sarabun New** และรัน xelatex **สองรอบ** เพื่อให้สารบัญครบ
(รอบเดียวสารบัญจะสั้นไปหนึ่งหน้า)

```bash
cd docs && xelatex carrier_pcb_manual.tex && xelatex carrier_pcb_manual.tex
```

## รูปอ้างอิง

| ไฟล์ | อุปกรณ์ |
|---|---|
| `reference_photos/concept_sketch_optical_bench.jpg` | ภาพร่างแนวคิดชุดสาธิต — เลเซอร์ · โพลาไรเซอร์สองตัว · lux meter |
| `reference_photos/gm25_370_motor_side_dimensions.jpg` | GM25-370 มองด้านข้าง ยาว 5.44 ซม. เกียร์บ็อกซ์ Ø2.43 ซม. เพลา Ø0.42 ซม. |
| `reference_photos/gm25_370_motor_front_dimensions.jpg` | GM25-370 หน้าแปลน เห็นรูยึดและเพลา D-shaft |
| `reference_photos/laser_module_ky008_dimensions.jpg` | โมดูลเลเซอร์ KY-008 หัวทองเหลือง Ø6.09 มม. |
| `reference_photos/light_sensor_gy302_bh1750_dimensions.jpg` | เซนเซอร์แสง GY-302 (BH1750) 1.87 × 1.49 ซม. ขา VCC/GND/SCL/SDA/ADDR |

ขนาดในรูปคือค่าที่วัดจากของจริง ใช้กำหนด clearance ของชิ้นพิมพ์
(เช่น แคลมป์เลเซอร์ Ø6.2 มม. มาจากหัวทองเหลือง Ø6.09 ที่วัดได้)
