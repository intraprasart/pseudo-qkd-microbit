// ============================================================
//  GM25-370 + L298N  -  micro:bit control (MakeCode JavaScript)
//  ขับวงล้อโพลาไรเซอร์ของชุดสาธิต Pseudo-QKD
// ------------------------------------------------------------
//  วางโค้ดนี้ในหน้า JavaScript ของ https://makecode.microbit.org
//  ไม่ต้องใช้ extension ใด ๆ (ใช้เฉพาะ pins/control/input/basic)
//
//  GM25-370 เป็นมอเตอร์ DC แปรงถ่าน + เกียร์ทดโลหะ Ø25 mm
//    -> สั่ง "หมุน/หยุด/เร็ว-ช้า" ได้ตรง ๆ ด้วย PWM
//    -> แต่ "องศา" ต้องอ่าน encoder แล้วป้อนกลับ (closed loop)
//       เพราะมอเตอร์ DC ไม่มีตำแหน่งในตัวเองเหมือนสเต็ปเปอร์
//
//  ใช้กับบอร์ดขยาย IOBIT V2.0 (KittenBot รหัส KBC9009A ที่ INEX จำหน่าย)
//  IOBIT เป็นบอร์ดแยกขาเฉย ๆ ไม่มีวงจรขับมอเตอร์ในตัว -> ยังต้องมี L298N แยกต่างหาก
//  (บอร์ด micro:Driver ของ INEX ก็ใช้แทนไม่ได้ เพราะจ่ายมอเตอร์ได้แค่ 3-5 V)
//
//  โครงจ่ายไฟ
//
//    PSU 12 V ─┬─► บั๊กคอนเวอร์เตอร์ 5 V ─► พอร์ต USB ของ IOBIT (ตัวละบอร์ด)
//              │      IOBIT ลดแรงดันเองแล้วเลี้ยง micro:bit ผ่านเอดจ์คอนเนกเตอร์
//              │      *** ห้ามป้อน 5 V เข้าขา 3V หรือคอนเนกเตอร์แบตของ micro:bit ***
//              │          ขาเหล่านั้นต่อตรงเข้าชิป nRF ซึ่งทนได้สูงสุด 3.6 V
//              │      ราง 5 V ของ IOBIT มีฟิวส์คืนสภาพ 1 A -> อย่าดึงเกินนี้
//              │
//              ├─► MOSFET ฝั่งไฟบวก ─► ขั้ว +12V ของ L298N ─► OUT1/OUT2 ─► มอเตอร์
//              │      (คุมด้วย P13 — เป็นสวิตช์ตัดไฟกำลัง ไม่ใช่ตัวคุมความเร็ว)
//              │
//              └─► GND: กราวด์เป็นเน็ตเดียว แต่แผ่นทองแดงแบ่งเป็นสองผืน
//                    ผืนกำลัง (L298N + มอเตอร์) กับผืนลอจิก (IOBIT + encoder)
//                    ต่อถึงกันที่ "จุดเดียว" คือขาลบของ C1 บนบอร์ดฐาน
//                    ห้ามให้กระแสมอเตอร์ไหลผ่านทองแดงผืนเดียวกับ encoder
//                    ไม่งั้นแรงดันตกจะกวนสัญญาณจน pulse หายหรือนับเกิน
//
//  การต่อสายสัญญาณ (เสียบที่คอนเนกเตอร์ 3 ขา S/V/G ของ IOBIT)
//    P1  -> ENA ของ L298N   (PWM ปรับความเร็ว)
//    P2  -> IN1             (ทิศทาง)
//    P12 -> IN2             (ทิศทาง)
//    P13 -> เกตของ Q2 ผ่าน R2 1k (ตัวขับ MOSFET ตัดไฟมอเตอร์)
//    P15 -> ลิมิตสวิตช์หาศูนย์ ผ่าน R11 1k และมี R10 10k ดึงขึ้น (ดู HAS_HOME_SWITCH)
//    GND ของ IOBIT -> กราวด์ของบอร์ดฐาน (ผ่าน J9 ขา 9 และเปลือกซ็อกเก็ต USB)
//
//    P8  -> Hall A ของ encoder
//    P16 -> Hall B          (ต่อหรือไม่ต่อก็ได้ — ดู USE_QUADRATURE)
//    Hall VCC/GND -> ต้องเสียบแถว 3.3 V ของ IOBIT เท่านั้น
//      *** IOBIT มีทั้งแถว 3.3 V และ 5 V ดูสกรีนบนบอร์ดให้ดี ***
//      ถ้าเสียบแถว 5 V สัญญาณ Hall จะกลายเป็น 5 V ย้อนเข้าขา micro:bit ซึ่งเกินสเปก
//
//  หมายเหตุ IOBIT: บนบอร์ดมีบัซเซอร์ต่อกับ P0 ผ่านสวิตช์เลื่อน
//    โค้ดนี้เลี่ยง P0 อยู่แล้ว แต่ควรปิดสวิตช์บัซเซอร์ไว้ด้วยเพื่อความเงียบ
//
//  วงจรสวิตช์ MOSFET ตัดไฟมอเตอร์ (อยู่บนบอร์ดฐาน — ดู docs/carrier_pcb_manual.pdf)
//  ต้องเป็นสวิตช์ "ฝั่งไฟบวก" (high-side) ด้วย P-channel เท่านั้น
//  ห้ามใช้ N-channel คั่นขากราวด์ของ L298N เพราะขา IN/ENA อ้างอิงกราวด์ตัวเดียวกัน
//  พอกราวด์ลอย ระดับลอจิกจะเพี้ยนหมดและไดรเวอร์อาจทำงานมั่ว
//
//        +12V ────┬───────────────●  S
//                 │              ┌─┴─┐
//                R1 47k          │Q1 │  P-ch  IRF4905 (หรือ IRF9540N)
//                 │              └─┬─┘
//                 ├────────────────● G      D ●──► +12V ของ L298N
//                 │                              │
//                 │                            C1 1000uF/25V (คร่อมที่ขา L298N)
//                 │                              │
//               D ●  Q2  2N7000 หรือ BS170 (TO-92)│
//        P13 ──R2─● G                            │
//              1k │                              │
//                R3 100k                         │
//                 │                              │
//        GND ─────┴──────────────────────────────┴─── (กราวด์ลอจิก)
//
//    ตรรกะ: P13 = 1 -> Q2 นำ -> เกต Q1 ถูกดึงลงกราวด์ -> Vgs = -12V -> Q1 นำ -> มอเตอร์มีไฟ
//           P13 = 0 หรือ "ลอย" -> Q2 ตัด -> R1 ดึงเกต Q1 ขึ้น +12V -> Vgs = 0 -> Q1 ตัด
//    -> เป็น active HIGH และ "ตัด" คือสถานะปลอดภัยโดยธรรมชาติ
//
//    R3 100k คือหัวใจ: ตอน micro:bit บูตหรือรีเซ็ต ขา P13 เป็นอินพุตลอย
//      R3 บังคับให้ Q2 ตัดในช่วงนั้น มอเตอร์จึงไม่มีทางมีไฟตอนบอร์ดยังไม่พร้อม
//      ซอฟต์แวร์อย่างเดียวกันไม่ได้ เพราะช่วงที่ยังไม่รันโค้ดคือช่วงที่มีปัญหาพอดี
//    C1 ต้องอยู่ "หลัง" MOSFET เสมอ เพื่อรับพลังงานเหนี่ยวนำตอนตัดไฟ
//      ผลข้างเคียงคือตอนเปิดจะมีกระแสกระชากชาร์จ C1
//      ตัวที่รับกระแสกระชากนั้นคือ C4 100uF บนราง +12V_FUSED ไม่ใช่คาปาซิเตอร์คร่อมเกต
//      (คาปาซิเตอร์คร่อม G-S หน่วง dVds/dt ไม่ได้ เพราะ Vgs ถูกตรึงอยู่แล้วช่วง Miller plateau)
//
//  ข้อแลกเปลี่ยนที่ต้องรู้: MOSFET ไม่ใช่อุปกรณ์นิรภัยแบบรีเลย์
//    หน้าสัมผัสรีเลย์เสียแล้วมักค้างที่ "เปิดวงจร" แต่ MOSFET เสียแล้วมักช็อตถาวร
//    คือมอเตอร์มีไฟตลอดโดยสั่งตัดไม่ได้ -> ต้องมีสวิตช์กลไกหรือปุ่ม e-stop
//    คั่นสาย +12V ไว้ด้วยเสมอ MOSFET ใช้สำหรับให้เฟิร์มแวร์จัดการไฟ ไม่ใช่แทน e-stop
//
//  เรื่องที่ต้องรู้เกี่ยวกับ L298N โดยเฉพาะ (เมื่อใช้กับบอร์ดฐานประจำสถานี)
//    1. ต้อง "ถอดฝาจัมเปอร์ ENA และ ENB ออกทั้งคู่ แล้วตัดขาทิ้ง"
//       ฝาจัมเปอร์ต่อขา ENA เข้าราง +5 V ตรง ๆ โดยไม่มีตัวต้านทานคั่นเลย
//       ถ้าคาไว้แล้ว micro:bit ขับ P1 ลงลอจิก 0 กระแสจะไหลย้อนเข้าขา P1
//       (ตัวต้านทาน R5 1k บนบอร์ดฐานจำกัดไว้ 5.0 mA ซึ่งอยู่ในพิกัด +-15 mA ของ nRF52833
//        ถ้าใช้ 220R จะได้ 22.7 mA ซึ่งเกินพิกัด)
//    2. ต้อง "ถอดจัมเปอร์ 5V-EN ออก" ด้วยเสมอ ไม่ว่าไฟเข้าจะเป็นเท่าไร
//       ช่อง +5V ของโมดูลจะกลายเป็น "ขาเข้า" ที่รับไฟจาก L7805 บนบอร์ดฐาน (ผ่าน J5 ขา 3)
//       เหตุผล: Q1 ตัดไฟ VMS เมื่อไร เรกูเลเตอร์ 78M05 ในตัวโมดูลก็ขาดไฟเลี้ยงตาม
//       เหลือ micro:bit ขับ 3.3 V เข้าชิปที่ไม่มีไฟ ซึ่งอาจ latch-up
//       และถ้าคาจัมเปอร์ไว้ ไฟ 5 V จาก L7805 จะย้อนเข้าขาออกของ 78M05 ขณะขาเข้าเป็น 0 V
//       และ "ห้าม" เอา 5V จาก L298N ไปเลี้ยงขา 3V ของ micro:bit
//    3. L298N เป็นบริดจ์ทรานซิสเตอร์ แรงดันตกราว 2 V -> จ่าย 12 V มอเตอร์ได้จริง ~10 V
//       (ความเร็ว/แรงบิดหายไปส่วนหนึ่ง เป็นเรื่องปกติของชิปตัวนี้)
//    4. กระแสได้ 2 A ต่อช่อง แต่ GM25-370 ตอนสตอลกินราว 1.5-2 A -> เฉียดขีดจำกัด
//       ต้องมีฮีตซิงก์ และห้ามปล่อยให้มอเตอร์ค้างสตอลนาน ๆ (มี timeout ในโค้ดแล้ว)
//    5. ลอจิก 3.3 V ของ micro:bit ขับขา IN ของ L298N ได้ (สเปกต้องการ >= 2.3 V)
// ============================================================


// ---------- 1. ขาที่ใช้ ----------
// ขาที่ห้ามแตะ: P3,P4,P6,P7,P9,P10 (จอ LED) | P5,P11 (ปุ่ม A/B) | P19,P20 (บัส I2C ในตัว)
// ขาที่เลี่ยงเพราะบอร์ด IOBIT: P0 มีบัซเซอร์ต่ออยู่ผ่านสวิตช์เลื่อนบนบอร์ด
//   ถ้าเอา PWM 2 kHz ไปลงขานี้แล้วสวิตช์บังเอิญเปิดค้าง บัซเซอร์จะร้องตลอดการสาธิต
//   จึงย้าย PWM ออกจาก P0 ไปเลย ไม่ต้องพึ่งว่าใครจะจำปิดสวิตช์
const PIN_PWM = AnalogPin.P1
const PIN_IN1 = DigitalPin.P2
const PIN_IN2 = DigitalPin.P12
const PIN_ENC_A = DigitalPin.P8
const PIN_ENC_B = DigitalPin.P16
const PIN_HOME = DigitalPin.P15
const PIN_MOTOR_PWR = DigitalPin.P13  // เกตของ Q2 ในวงจรขับ MOSFET (ใช้ P14 แทนได้)

// ---------- 2. ชุดขับ (ค่าตามสเปกชุดสาธิต) ----------
const ENC_PPR = 11            // pulse ต่อรอบเพลามอเตอร์ ต่อ 1 ช่องสัญญาณ (ดูฉลากมอเตอร์)
const GEAR_I = 34             // อัตราทดในตัวมอเตอร์ (เลข i## บนฉลาก เช่น ppm-i34)
const GEAR_WHEEL = 4          // เฟือง 18T -> วงล้อ 72T = ทดอีก 4 เท่า

// นับช่อง A ขอบขาขึ้นอย่างเดียว = 11 x 34 x 4 = 1496 pulse ต่อวงล้อ 1 รอบ
// -> ความละเอียด 0.241 องศา/pulse ซึ่งละเอียดกว่าเกณฑ์ +-1 องศาของโพรโทคอลมาก
//    จึงไม่จำเป็นต้องอ่านแบบ quadrature x4
const TICKS_PER_WHEEL_REV = ENC_PPR * GEAR_I * GEAR_WHEEL

const SPEED_MAX = 70          // % เพดานความเร็วตอนวิ่งเข้าเป้า
const SPEED_MIN = 25          // % ความเร็วต่ำสุดที่ยังเอาชนะแรงเสียดทานได้ (ลองปรับเอง)
const KP = 0.35               // เกน P: มากไปแกว่ง น้อยไปไปไม่ถึง
const TOL_TICKS = 4           // ยอมรับ +-4 pulse (~1 องศาที่วงล้อ) ว่าถึงเป้าแล้ว
const BACKLASH_TICKS = 15     // ระยะถอยหลังก่อนเข้าเป้า (ระยะฟรีของเฟือง 0.57 องศา ~ 2.4 pulse
                              //  เผื่อไว้เยอะหน่อยให้ครอบระยะฟรีของเกียร์ทดในมอเตอร์ด้วย)
const MOVE_TIMEOUT = 5000     // ms — กันมอเตอร์ค้างสตอลจนไดรเวอร์ร้อน

const USE_QUADRATURE = false  // true = ต่อสาย Hall B แล้วให้ระบบรู้ทิศจริง
const HAS_HOME_SWITCH = false // true = ติดตั้ง J11 แล้วและเดินสายเข้าหน้าสัมผัส NC ของสวิตช์
                              // (NC: พัก = ปิด = อ่านได้ 0 | ถึงศูนย์ = เปิด = อ่านได้ 1
                              //  สายขาดก็อ่านได้ 1 -> homeWheel() จึงตรวจสองจังหวะ)
const PWR_ACTIVE_HIGH = true  // วงจร 2N7000 + P-ch ในหัวไฟล์เป็น active HIGH
                              // ถ้าประกอบวงจรขับแบบกลับตรรกะ ให้ตั้ง false
const PWR_SETTLE_MS = 100     // รอ C1 ชาร์จจนไฟ 12 V ตั้งตัวก่อนสั่งมอเตอร์
                              // (MOSFET สลับในระดับไมโครวินาที เวลาที่รอคือเวลาชาร์จ C1
                              //  ไม่ใช่เวลาเด้งของหน้าสัมผัสแบบรีเลย์ จึงสั้นกว่าเดิมมาก)


// ---------- 3. สถานะ ----------
let ticks = 0         // ตำแหน่งวงล้อสะสม (pulse) นับจากศูนย์
let dirSign = 1       // ทิศที่สั่งล่าสุด: +1 / -1
let homed = false
let motorPowered = false


// ---------- 4. ขับมอเตอร์ ----------

// speed = -100..+100  (ลบ = หมุนกลับทาง, 0 = ปล่อยฟรี)
function motorRun(speed: number) {
    if (speed > 100) { speed = 100 }
    if (speed < -100) { speed = -100 }

    if (speed > 0) {
        dirSign = 1
        pins.digitalWritePin(PIN_IN1, 1)
        pins.digitalWritePin(PIN_IN2, 0)
    } else if (speed < 0) {
        dirSign = -1
        pins.digitalWritePin(PIN_IN1, 0)
        pins.digitalWritePin(PIN_IN2, 1)
    } else {
        pins.digitalWritePin(PIN_IN1, 0)
        pins.digitalWritePin(PIN_IN2, 0)
    }
    pins.analogWritePin(PIN_PWM, Math.round(Math.abs(speed) * 1023 / 100))
}

// ปล่อยฟรี (IN1=IN2=0 -> วงล้อไหลตามแรงเฉื่อย)
function motorCoast() {
    pins.analogWritePin(PIN_PWM, 0)
    pins.digitalWritePin(PIN_IN1, 0)
    pins.digitalWritePin(PIN_IN2, 0)
}

// เบรก (IN1=IN2=1 -> ลัดขดลวด หยุดไวกว่า coast มาก)
function motorBrake() {
    pins.digitalWritePin(PIN_IN1, 1)
    pins.digitalWritePin(PIN_IN2, 1)
    pins.analogWritePin(PIN_PWM, 1023)
    basic.pause(60)
    motorCoast()
}


// ---------- 4b. MOSFET ตัดไฟกำลัง 12 V ----------
// MOSFET ตัดไฟทั้งราง ไม่ใช่ตัวคุมการหมุน
// การเปิด-ปิดมอเตอร์ระหว่างใช้งานปกติให้ใช้ ENA/IN ของ L298N (motorCoast/motorBrake)
// ใช้ MOSFET เมื่อจะ "พักระบบ" หรือ "ตัดเพราะตรวจพบความผิดปกติ" เท่านั้น

function motorPwrWrite(on: boolean) {
    let level = 0
    if (on == PWR_ACTIVE_HIGH) {
        level = 1
    } else {
        level = 0
    }
    pins.digitalWritePin(PIN_MOTOR_PWR, level)
}

function motorPowerOn() {
    motorCoast()                       // ให้ไดรเวอร์อยู่ในสถานะปลอดภัยก่อนจ่ายไฟเข้า
    motorPwrWrite(true)
    basic.pause(PWR_SETTLE_MS)
    motorPowered = true
}

function motorPowerOff() {
    motorCoast()                       // ดับคำสั่งมอเตอร์ก่อน แล้วค่อยตัดไฟกำลัง
    basic.pause(60)                    // ให้กระแสในขดลวดคายผ่านไดโอดของ L298N ลง C1 ก่อน
    motorPwrWrite(false)
    motorPowered = false
    // ตัดไฟแล้ววงล้ออาจไหลต่อด้วยแรงเฉื่อย encoder ยังนับอยู่แต่ dirSign ไม่ตรงจริง
    // -> ถือว่าตำแหน่งเชื่อถือไม่ได้ ต้องหาศูนย์ใหม่
    homed = false
}


// ---------- 5. อ่าน encoder ----------
// ใช้ event ของขา เร็วกว่าการ poll ใน loop มาก
// ข้อจำกัดจริง: ความถี่ pulse ขึ้นกับ "เพลามอเตอร์" ไม่ใช่เพลาขาออก
//   12 V ไม่มีโหลด เพลามอเตอร์ ~7,000 rpm x 11 PPR ~ 1.3 kHz
//   ซึ่งเฉียดขีดที่ micro:bit นับทันพอดี -> จึงจำกัด SPEED_MAX ไว้ 70%
//   ถ้าพบว่าตำแหน่งเพี้ยนสะสม ให้ลด SPEED_MAX ลงอีก
function setupEncoder() {
    pins.setPull(PIN_ENC_A, PinPullMode.PullUp)
    pins.setEvents(PIN_ENC_A, PinEventType.Edge)
    if (USE_QUADRATURE) {
        pins.setPull(PIN_ENC_B, PinPullMode.PullUp)
    }
    // หมายเหตุ: บรรทัดล่างต้องอ้างขาเดียวกับ PIN_ENC_A เสมอ
    // ถ้าย้าย Hall A ไปขาอื่น ต้องแก้ทั้ง PIN_ENC_A และ MICROBIT_ID_IO_Pxx ให้ตรงกัน
    control.onEvent(
        EventBusSource.MICROBIT_ID_IO_P8,
        EventBusValue.MICROBIT_PIN_EVT_RISE,
        function () {
            if (USE_QUADRATURE) {
                // ขอบขาขึ้นของ A: ดูสถานะ B เพื่อบอกทิศจริง
                if (pins.digitalReadPin(PIN_ENC_B) == 0) {
                    ticks += 1
                } else {
                    ticks -= 1
                }
            } else {
                ticks += dirSign
            }
        }
    )
}


// ---------- 6. คุมตำแหน่งแบบวงปิด ----------

// วิ่งไปตำแหน่งสัมบูรณ์ (pulse) — คืน true ถ้าถึงเป้าจริงในเวลาที่กำหนด
function goToTicks(target: number, timeoutMs: number) {
    if (!motorPowered) {
        return false                    // MOSFET ยังตัดอยู่ สั่งไปก็ไม่หมุน
    }
    let t0 = input.runningTime()
    let err = target - ticks

    while (Math.abs(err) > TOL_TICKS) {
        if (input.runningTime() - t0 > timeoutMs) {
            motorBrake()
            return false                    // ติดขัด / KP ไม่พอ / มอเตอร์สตอล
        }
        let cmd = KP * err
        if (cmd > SPEED_MAX) { cmd = SPEED_MAX }
        if (cmd < -SPEED_MAX) { cmd = -SPEED_MAX }
        // เติมความเร็วขั้นต่ำ ไม่งั้นช่วงใกล้เป้าแรงบิดไม่พอจะขยับ
        if (cmd > 0 && cmd < SPEED_MIN) { cmd = SPEED_MIN }
        if (cmd < 0 && cmd > -SPEED_MIN) { cmd = -SPEED_MIN }

        motorRun(cmd)
        basic.pause(10)                     // คาบควบคุม 100 Hz
        err = target - ticks
    }
    motorBrake()
    return true
}

// หมุนวงล้อไปยังมุมสัมบูรณ์ (องศา, 0 = ตำแหน่งศูนย์)
// เข้าเป้าจากทิศเดียวเสมอ เพื่อกินระยะฟรีของเฟืองให้หมดก่อน
//   -> ถอยไปต่ำกว่าเป้า BACKLASH_TICKS แล้วค่อยไต่ขึ้นมาหาเป้า
function goToWheelDegrees(deg: number) {
    let target = Math.round(deg * TICKS_PER_WHEEL_REV / 360)

    if (ticks > target - BACKLASH_TICKS) {
        // อยู่เลยเป้าหรือใกล้เกินไป -> ถอยลงไปตั้งหลักก่อน
        if (!goToTicks(target - BACKLASH_TICKS * 2, MOVE_TIMEOUT)) {
            return false
        }
        basic.pause(150)                    // ปล่อยให้หยุดนิ่งจริงก่อนเข้าเป้า
    }
    return goToTicks(target, MOVE_TIMEOUT)
}

// ตั้งมุมโพลาไรเซชันตามเบซิสและบิตของโพรโทคอล
//   เบซิส R (+) : bit 0 -> 0 องศา   , bit 1 -> 90 องศา
//   เบซิส X (x) : bit 0 -> 45 องศา  , bit 1 -> 135 องศา
function setPolarization(basis: string, bit: number) {
    let deg = 0
    if (basis == "R") {
        if (bit == 1) { deg = 90 }
    } else {
        deg = 45
        if (bit == 1) { deg = 135 }
    }
    return goToWheelDegrees(deg)
}


// ---------- 7. หาศูนย์ ----------
// encoder เป็นแบบนับเพิ่ม (incremental) -> ปิดเครื่องแล้วตำแหน่งหายทุกครั้ง
// ต้องหาศูนย์ใหม่ทุกครั้งที่เปิดเครื่อง ไม่งั้นมุมทุกมุมจะเลื่อนไปหมด
// ลิมิตสวิตช์ต่อที่หน้าสัมผัส NC และมี R10 10k ดึงขึ้นบนบอร์ดฐาน ดังนั้น
//   พัก (ยังไม่ถึงศูนย์) = หน้าสัมผัสปิด = ขา P15 อ่านได้ 0
//   ถึงศูนย์           = หน้าสัมผัสเปิด = R10 ดึงขึ้น = อ่านได้ 1
//   สายขาด/ไม่ได้เสียบ  = ก็อ่านได้ 1 เหมือนกัน
// สองกรณีหลังแยกกันไม่ออกถ้าอ่านค่าครั้งเดียว จึงต้องหาศูนย์แบบสองจังหวะ
// บังคับให้ "เห็นสวิตช์เปลี่ยนสถานะจริง" ก่อน ไม่งั้นสายขาดจะทำให้ตั้งศูนย์
// ผิดตำแหน่งอย่างเงียบ ๆ ซึ่งเป็นความล้มเหลวที่แย่ที่สุดสำหรับการวัด QBER
function homeWheel() {
    if (HAS_HOME_SWITCH) {
        pins.setPull(PIN_HOME, PinPullMode.PullNone)   // R10 บนบอร์ดฐานทำหน้าที่นี้แล้ว
        let t0 = input.runningTime()

        // จังหวะที่ 1 — ถ้าอ่านได้ 1 อยู่แล้ว ต้องเดินหน้าออกจากสวิตช์จนอ่านได้ 0
        //   ถ้าไม่มีวันเป็น 0 แปลว่าสายขาดหรือยังไม่ได้เสียบ J11
        if (pins.digitalReadPin(PIN_HOME) == 1) {
            motorRun(SPEED_MIN)
            while (pins.digitalReadPin(PIN_HOME) == 1) {
                if (input.runningTime() - t0 > 2000) {
                    motorBrake()
                    return false                       // สวิตช์ไม่ตอบสนอง = สายขาด
                }
                basic.pause(5)
            }
            motorBrake()
            basic.pause(200)
        }

        // จังหวะที่ 2 — คลานถอยเข้าหาสวิตช์จนหน้าสัมผัสเปิด (อ่านได้ 1)
        t0 = input.runningTime()
        motorRun(-SPEED_MIN - 5)
        while (pins.digitalReadPin(PIN_HOME) == 0) {
            if (input.runningTime() - t0 > 8000) {
                motorBrake()
                return false                           // ไม่เจอสวิตช์
            }
            basic.pause(5)
        }
        motorBrake()
        basic.pause(200)
        ticks = 0
        homed = true
        // ถอยออกจากสวิตช์แล้วกลับเข้าศูนย์จากทิศเดียวกับการใช้งานปกติ
        goToTicks(BACKLASH_TICKS * 2, MOVE_TIMEOUT)
        ticks = BACKLASH_TICKS * 2
        goToTicks(0, MOVE_TIMEOUT)
        return true
    } else {
        // ไม่มีสวิตช์: หมุนวงล้อด้วยมือให้ตรงขีด 0 องศา แล้วกดปุ่ม A
        ticks = 0
        homed = true
        return true
    }
}


// ---------- 8. เครื่องมือช่วยตั้งค่า ----------

// วัดรอบต่อนาทีของวงล้อ (ใช้ตรวจว่ามอเตอร์/ไดรเวอร์ทำงานปกติ)
function measureWheelRPM(windowMs: number) {
    let start = ticks
    basic.pause(windowMs)
    let d = Math.abs(ticks - start)
    return d * 60000 / (TICKS_PER_WHEEL_REV * windowMs)
}

// ตรวจว่า TICKS_PER_WHEEL_REV ตรงกับของจริงไหม
// วิธีใช้: ทำเครื่องหมายบนวงล้อ -> เรียกฟังก์ชันนี้ -> มอเตอร์หมุน 3 วินาที
//          -> นับว่าวงล้อหมุนไปกี่รอบ -> ค่าที่ถูก = เลขที่โชว์ / จำนวนรอบ
//          ถ้าไม่ตรงกับ 1496 แปลว่า ENC_PPR หรือ GEAR_I บนฉลากไม่ตรงกับของจริง
// ใช้ครั้งเดียวตอนตั้งเครื่อง: ผูกกับปุ่มชั่วคราวแล้วถอดออก
// (ไม่ผูกไว้ถาวรเพราะเผลอสั่งแล้วมอเตอร์วิ่งเต็มสามวินาทีโดยไม่ได้ตั้งใจ)
function calibrate() {
    if (!motorPowered) {
        motorPowerOn()
    }
    ticks = 0
    motorRun(40)
    basic.pause(3000)
    motorBrake()
    basic.pause(300)
    basic.showNumber(Math.abs(ticks))
}


// ---------- 9. โปรแกรมหลัก ----------
// บรรทัดแรกสุดต้องสั่งตัดไฟมอเตอร์ก่อนทำอย่างอื่น
// (ระหว่างที่บอร์ดยังบูตอยู่ ขา P13 เป็นอินพุตลอย — ตัวต้านทาน R3 100k ภายนอกคือ
//  ตัวกันไม่ให้มอเตอร์มีไฟในช่วงนั้น ซอฟต์แวร์อย่างเดียวกันไม่ได้)
motorPwrWrite(false)
motorPowered = false

setupEncoder()
pins.analogWritePin(PIN_PWM, 0)
pins.analogSetPeriod(PIN_PWM, 500)   // 500 us = 2 kHz
                                     // L298N ใช้ช่วง 1-5 kHz กำลังดี
                                     // สูงกว่านี้ไดโอดบนบอร์ดตามไม่ทัน ชิปจะร้อน
motorCoast()
basic.showString("M")

// ปุ่ม A = จ่ายไฟมอเตอร์ + หาศูนย์
//          (ถ้าไม่มีลิมิตสวิตช์ ให้หมุนวงล้อด้วยมือมาที่ 0 องศาก่อนกด)
input.onButtonPressed(Button.A, function () {
    motorPowerOn()
    if (homeWheel()) {
        basic.showIcon(IconNames.Yes)
    } else {
        basic.showIcon(IconNames.No)
    }
    basic.pause(500)
    basic.showString("M")
})

// ปุ่ม B = ไล่มุมทีละขั้น 0 -> 45 -> 90 -> 135 -> 0 ...
let angleIndex = 0
input.onButtonPressed(Button.B, function () {
    if (!homed) {
        basic.showString("H")            // ยังไม่หาศูนย์ มุมจะไม่ตรง
        basic.pause(500)
        basic.showString("M")
        return
    }
    angleIndex = (angleIndex + 1) % 4
    let ok = goToWheelDegrees(angleIndex * 45)
    if (ok) {
        basic.showNumber(angleIndex * 45)
    } else {
        basic.showIcon(IconNames.No)     // ไปไม่ถึง — ติดขัดหรือ SPEED_MIN ต่ำไป
    }
    basic.pause(600)
    basic.showString("M")
})

// A+B = หยุดฉุกเฉิน: เบรกก่อน แล้วตัดไฟกำลัง (ต้องกด A หาศูนย์ใหม่ก่อนใช้งานต่อ)
//       หมายเหตุ: นี่คือการหยุดด้วยซอฟต์แวร์ ไม่ใช่ e-stop จริง
//       e-stop จริงต้องเป็นสวิตช์กลไกคั่นสาย +12V ที่กดแล้วตัดโดยไม่พึ่งเฟิร์มแวร์
input.onButtonPressed(Button.AB, function () {
    motorBrake()
    motorPowerOff()
    basic.showIcon(IconNames.Square)
    basic.pause(500)
    basic.showString("M")
})
