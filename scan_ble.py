#!/usr/bin/env python3
"""Bluetooth LE diagnostic scanner for the Pseudo-QKD demo.

On macOS the micro:bit usually shows up WITHOUT a name and without advertising the
UART service, so it cannot be told apart from dozens of other unnamed BLE devices
by the advertisement alone. This tool therefore also *connect-probes* the closest
unnamed devices and checks their GATT for the Nordic UART Service — the same
trick the server uses to find the boards.

Bring both micro:bits right next to the computer before running this.
"""
import asyncio

NUS = "6e400001"          # Nordic UART Service prefix exposed by the micro:bit
PROBE_RSSI_MIN = -75      # only connect-probe devices this close or closer
PROBE_MAX = 10            # cap the number of probes
CONNECT_TIMEOUT = 8.0


async def main() -> None:
    try:
        from bleak import BleakScanner, BleakClient
    except ImportError:
        print("ยังไม่ได้ติดตั้ง bleak — ดับเบิลคลิก Start_PseudoQKD ก่อนหนึ่งครั้งเพื่อสร้าง .venv")
        return

    print("=== สแกนหาอุปกรณ์ Bluetooth (BLE) ~12 วินาที ===")
    print("ถ้า macOS เด้งถามสิทธิ์ Bluetooth ให้กด Allow / OK\n")
    try:
        result = await BleakScanner.discover(timeout=12.0, return_adv=True)
    except Exception as exc:  # noqa: BLE001
        print(f"เกิดข้อผิดพลาดขณะสแกน: {exc}")
        print("-> มักเกิดจาก Bluetooth ปิด หรือยังไม่อนุญาตสิทธิ์ให้ Terminal")
        return

    named, adv_microbits, nameless = [], [], []
    for value in result.values():
        try:
            dev, adv = value
        except Exception:  # noqa: BLE001
            continue
        name = dev.name or getattr(adv, "local_name", None) or ""
        rssi = getattr(adv, "rssi", None)
        uuids = [str(u).lower() for u in (getattr(adv, "service_uuids", None) or [])]
        if "micro:bit" in name.lower() or any(u.startswith(NUS) for u in uuids):
            adv_microbits.append((name or "(ไม่มีชื่อ)", rssi))
        elif name:
            named.append((name, rssi))
        else:
            nameless.append((rssi if rssi is not None else -999, dev))

    total = len(named) + len(adv_microbits) + len(nameless)
    if total == 0:
        print("ไม่พบอุปกรณ์ Bluetooth เลย -> Bluetooth ปิด หรือยังไม่อนุญาตสิทธิ์ให้ Terminal")
        return

    print(f"พบอุปกรณ์ทั้งหมด {total} ตัว "
          f"(มีชื่อ {len(named)} · ไม่มีชื่อ {len(nameless)} · เข้าข่ายจาก advertise {len(adv_microbits)})\n")

    if adv_microbits:
        print("** เจอ micro:bit จากการ advertise โดยตรง **")
        for name, rssi in adv_microbits:
            print(f"  <== {name}   (rssi={rssi})")
        print(f"\n>> รวม {len(adv_microbits)} ตัว — ถ้าครบ 2 กด Connect ในหน้าเว็บได้เลย")
        return

    # --- macOS path: connect-probe the closest unnamed devices ---
    nameless.sort(key=lambda x: x[0], reverse=True)
    probes = [(r, d) for r, d in nameless if r >= PROBE_RSSI_MIN][:PROBE_MAX]
    if not probes:
        print("ไม่มีอุปกรณ์ที่อยู่ใกล้พอจะลองเชื่อมต่อ (สัญญาณอ่อนทั้งหมด)")
        print("-> เอา micro:bit มาวางชิดคอมพิวเตอร์ แล้วรันใหม่")
        return

    print(f"macOS ไม่โชว์ชื่อ micro:bit — กำลังลองเชื่อมต่ออุปกรณ์ที่ใกล้ที่สุด "
          f"{len(probes)} ตัว เพื่อตรวจหา UART service")
    print("(อาจใช้เวลาสักครู่ต่อหนึ่งตัว)\n")

    found = 0
    for idx, (rssi, dev) in enumerate(probes, 1):
        print(f"  [{idx}/{len(probes)}] rssi={rssi} ... ", end="", flush=True)
        client = BleakClient(dev)
        try:
            await asyncio.wait_for(client.connect(), timeout=CONNECT_TIMEOUT)
        except Exception as exc:  # noqa: BLE001
            print(f"ต่อไม่ได้ ({type(exc).__name__})")
            continue
        try:
            has_nus = any(str(s.uuid).lower().startswith(NUS) for s in client.services)
        except Exception:  # noqa: BLE001
            has_nus = False
        try:
            await client.disconnect()
        except Exception:  # noqa: BLE001
            pass
        if has_nus:
            found += 1
            print("✅ เป็น micro:bit! (มี UART service)")
        else:
            print("ไม่ใช่ micro:bit")

    print(f"\n>> พบ micro:bit (มี UART service) {found} ตัว (ต้องการ 2)")
    if found >= 2:
        print("   เยี่ยม! ปิดหน้าต่าง server เดิม แล้วดับเบิลคลิก Start_PseudoQKD.command ใหม่ → กด Connect")
    elif found == 1:
        print("   เจอแค่ตัวเดียว — เอาอีกตัวมาวางชิดคอม แล้วรันใหม่")
    else:
        print("   ยังไม่เจอ — ตรวจ: ตั้ง 'No Pairing Required' ใน Project Settings แล้วแฟลชใหม่,")
        print("   และเอาบอร์ดมาวางชิดคอมพิวเตอร์")


if __name__ == "__main__":
    asyncio.run(main())
