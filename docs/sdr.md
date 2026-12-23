# SDR on Termux — quick notes

## Hardware
- RTL-SDR v3/v4 blog dongle via USB-OTG hub (powered hub recommended)
- Many phones need USB-C OTG adapter

## Android permission dance
1. Install *RTL-SDR Driver* APK (keuwlsoft) from Play Store
2. Plug dongle, open the APK, grant permission ("Use by default")
3. In Termux: `rtl_test -t`

If `rtl_test` complains "usb_claim_interface error -3":
- You need the rtl_tcp bridge: tap *"Start RTL-TCP server"* in the Driver APK,
  then in Termux: `rtl_tcp -a 127.0.0.1` isn't needed — just use any tool with
  `-d rtl_tcp=127.0.0.1:1234` where it supports it. For raw rtl_power/rtl_fm
  on Termux, the dongle must be claimed by the Termux process directly, which
  only works if the Android USB permission is granted to Termux (via `termux-usb`).

## Termux USB permission (no root needed)
```
termux-usb -l                     # list USB devices
termux-usb -r /dev/bus/usb/...    # request permission (pops Android dialog)
termux-usb -e rtl_test /dev/bus/usb/...   # run with permission
```

## Useful recipes

| Band                 | Command                                              |
|----------------------|------------------------------------------------------|
| FM broadcast scan    | `sdr-spectrum 88M 108M 25k 30`                       |
| Pager (POCSAG)       | `rtl_fm -f 931.5M -s 22050 \| multimon-ng -t raw -a POCSAG1200 /dev/stdin` |
| ADS-B aircraft       | `adsb view`                                          |
| Wideband sniffer     | `rtl_power -f 400M:500M:10k -g 40 -i 1 -e 60s out.csv` |

## Diagnosing a bad dongle
- `rtl_test` reports "Lost at least X bytes" → USB cable/hub too slow
- "PLL not locked" → bad clock chip (RTFM for replacement)
- No frequency response → antenna not connected / wrong connector (SMA vs MCX)
