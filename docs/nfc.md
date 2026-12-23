# NFC / RFID key cloning — hardware guide

## 1. Phone NFC (built-in)

Covered by `nfcread`. Uses the Termux:API bridge.
- Reads passive 13.56MHz tags: Mifare UID, NDEF records
- Cannot do Mifare Classic key cracking (Android NFC is read-only for crypto-1 ops)
- Cannot emulate a card in Termux (need Android Xposed/HCE)

## 2. USB readers (via OTG)

### PN532 (cheap, best for hobbyists)
Plug via USB-UART (CP2102) or I2C→USB adapter.
```
nfcusb list   # should list the pn532_usb
nfcusb poll   # dump UID, ATQA, SAK
```
For Mifare Classic key cracking:
```
mfoc -O card-dump.mfd           # needs at least one known key
mfcuk -C -R 0:A -s 250 -S 250   # dark-side attack, slow
```

### ACR122U
Same as PN532 but needs `libnfc` built with `--with-drivers=acr122_usb`.
Our build enables all drivers by default.

## 3. Flipper Zero
Treat as a serial device. In Termux:
```
termux-usb -l
termux-usb -r /dev/bus/usb/001/002   # request permission
screen /dev/ttyACM0 115200           # open CLI
```
Flipper CLI commands (from phone):
```
nfc read
nfc save <name>
```
Transfer `.nfc` files via `adb pull` or Termux SSH.

## 4. Proxmark3
Requires `proxmark3` client built from source (not packaged for Termux yet).
```
cd ~/termux-toolkit/src
git clone --depth 1 https://github.com/RfidResearchGroup/proxmark3
# Build is non-trivial on aarch64; usually easier to drive PM3 from a laptop
```

## 5. Physical metal keys (not NFC)

See `key-analyze` in `bin/`. Workflow:
1. Flat key on contrasting background with a coin for scale
2. `snap`
3. `key-analyze`
4. Have the AI verify the bitting from the annotated photo
