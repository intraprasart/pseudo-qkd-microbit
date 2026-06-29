#!/bin/bash
#  Pseudo-QKD Demonstrator — ตัวเรียกใช้แบบดับเบิลคลิก (macOS)
#  โหมด: micro:bit จริง (--ble)
#  ใช้ virtual environment (.venv) ในโฟลเดอร์นี้ เพื่อไม่ให้ปนกับ Python อื่นในเครื่อง

cd "$(dirname "$0")" || exit 1
clear
echo "=================================================="
echo "   Pseudo-QKD Demonstrator"
echo "   กำลังเริ่มระบบ (โหมด micro:bit จริง)"
echo "=================================================="
echo

VENV=".venv"
PY="$VENV/bin/python"

# ถ้า .venv เดิมใช้ไม่ได้ (เช่นย้ายเครื่อง) ให้สร้างใหม่
if [ -e "$PY" ] && ! "$PY" -c "import sys" >/dev/null 2>&1; then
  echo "• .venv เดิมใช้ไม่ได้ — กำลังสร้างใหม่"
  rm -rf "$VENV"
fi

# 1) ถ้ายังไม่มี .venv ให้หา Python มาสร้าง (Finder ไม่โหลด conda จึงต้องลองหลายที่)
if [ ! -x "$PY" ]; then
  PYBOOT=""
  for c in python3 \
           /opt/homebrew/Caskroom/miniforge/base/bin/python3 \
           "$HOME/miniforge3/bin/python3" "$HOME/miniconda3/bin/python3" "$HOME/anaconda3/bin/python3" \
           /opt/homebrew/bin/python3 /usr/local/bin/python3 /usr/bin/python3; do
    if command -v "$c" >/dev/null 2>&1; then PYBOOT="$(command -v "$c")"; break; fi
    if [ -x "$c" ]; then PYBOOT="$c"; break; fi
  done
  if [ -z "$PYBOOT" ]; then
    echo "❌ ไม่พบ Python 3 — ติดตั้งจาก https://www.python.org/downloads/"
    read -r -p "กด Enter เพื่อปิด..." _; exit 1
  fi
  echo "• สร้างสภาพแวดล้อมครั้งแรกด้วย: $PYBOOT  ($("$PYBOOT" --version 2>&1))"
  "$PYBOOT" -m venv "$VENV" || { echo "❌ สร้าง .venv ไม่สำเร็จ"; read -r -p "Enter..." _; exit 1; }
fi

# 2) ติดตั้งไลบรารีถ้ายังไม่ครบ (ครั้งแรกอาจใช้เวลา 1-2 นาที — จะมีแถบโหลดให้เห็น)
if ! "$PY" -c "import fastapi, uvicorn, bleak" >/dev/null 2>&1; then
  echo "• ติดตั้งไลบรารีที่จำเป็น (ครั้งแรกเท่านั้น)..."
  "$PY" -m pip install --upgrade pip >/dev/null 2>&1
  if ! "$PY" -m pip install -r requirements.txt; then
    echo "❌ ติดตั้งไลบรารีไม่สำเร็จ — ตรวจการเชื่อมต่ออินเทอร์เน็ตแล้วลองใหม่"
    read -r -p "กด Enter เพื่อปิด..." _; exit 1
  fi
fi
echo

URL="http://127.0.0.1:8000"
# 3) รอจน server พร้อม แล้วเปิดเบราว์เซอร์ให้อัตโนมัติ
(
  for _ in $(seq 1 60); do
    if /usr/bin/curl -s -o /dev/null "$URL/api/status"; then open "$URL"; break; fi
    sleep 0.5
  done
) &

echo "🚀 เปิด server ที่ $URL"
echo "   • ถ้าเบราว์เซอร์ไม่เด้งขึ้นเอง ให้กด Cmd ค้างแล้วคลิกลิงก์ $URL"
echo "   • ปิดหน้าต่างนี้ หรือกด Control-C เพื่อหยุด server"
echo
"$PY" run.py --ble

echo
echo "server หยุดทำงานแล้ว"
read -r -p "กด Enter เพื่อปิดหน้าต่าง..." _
