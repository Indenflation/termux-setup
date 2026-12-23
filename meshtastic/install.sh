#!/data/data/com.termux/files/usr/bin/bash
# meshtastic sub-project installer
set -euo pipefail
echo "[*] installing meshtastic Python lib ..."
pip install --break-system-packages --quiet meshtastic

# pyserial on Termux needs its POSIX dispatch patched so Android counts as Linux
LP="$(python -c 'import serial.tools.list_ports_posix as m; print(m.__file__)')"
if ! grep -q 'android' "$LP"; then
  echo "[*] patching pyserial for Android ($LP) ..."
  sed -i "s/^if plat\[:5\] == 'linux':.*$/if plat[:5] == 'linux' or plat[:7] == 'android':    # Linux + Termux\/Android/" "$LP"
fi

echo "[*] marker: $HOME/.tk-mesh (optional)"
: > "$HOME/.tk-mesh"

echo "done. Plug your LoRa radio via USB-OTG, then:"
echo "   usb-request /dev/bus/usb/001/XXX"
echo "   mesh status"
