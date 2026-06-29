#!/bin/bash
#  เครื่องมือตรวจ Bluetooth — ดับเบิลคลิกเพื่อดูว่าคอมเห็นอุปกรณ์ BLE อะไรบ้าง
#  และเจอ micro:bit (Alice/Bob) หรือยัง

cd "$(dirname "$0")" || exit 1
clear
echo "=================================================="
echo "   ตรวจ Bluetooth — หา micro:bit (Alice/Bob)"
echo "=================================================="
echo

PY=".venv/bin/python"
if [ ! -x "$PY" ]; then
  # ถ้ายังไม่มี .venv ให้รัน Start_PseudoQKD ก่อนหนึ่งครั้ง แต่ลองหา python อื่นให้
  PY="$(command -v python3 || true)"
fi
if [ -z "$PY" ]; then
  echo "❌ ไม่พบ Python — ดับเบิลคลิก Start_PseudoQKD.command หนึ่งครั้งก่อน"
  read -r -p "กด Enter เพื่อปิด..." _; exit 1
fi

"$PY" scan_ble.py

echo
read -r -p "กด Enter เพื่อปิดหน้าต่าง..." _
