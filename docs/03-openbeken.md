# 03 — Stock Tuya → OpenBeken (the intermediate stage)

This stage predates the Matter work and is summarised here for completeness. It
put the plug on **OpenBK7238 1.18.318**, which is what later made the wireless
Matter install possible (its `/api/flash` endpoint is the write primitive).

If local control is all you want, you can stop here.

## Method

Flashed **wirelessly** via Tuya's own LAN-OTA path, using the owner's own
`localKey` + `secKey` (docs/02) and the
[wulfftech/tuya-devices-research](https://github.com/wulfftech/tuya-devices-research)
tooling. No UART, no case opening.

- Image used: a proven OpenBeken `RCZL` container built from
  `OpenBK7238_QIO_<ver>.bin` (the project's `build_m3_openbeken_image.py`
  de-interleaves the raw app to logical form and wraps it as a bare-xz `RCZL`
  diff2ya container — the same format docs/05 reuses for Matter).
- The container is delivered over the device's local `:6668` session; the
  completion check is `fileHmac = HMAC-SHA256(secKey, uppercase-hex(SHA256(file)))`.

## Provisioning after flashing

OpenBeken needs the pin map set (it isn't baked into the image). The verified
roles for this board are in docs/01. Startup command used:

```
backlog startDriver BL0942; setButtonTimes 50 3 5; addEventHandler OnHoldStart 9 OpenAP
```

(set via `GET /startup_command?data=<enc>&startup_cmd=1` — the `startup_cmd=1`
field is required or the endpoint just returns the form).

## State at end of this stage

- OpenBeken reachable at `http://192.168.10.148`, web UI + REST working.
- Relay (P24), button (P9), Wi-Fi LED (P8) all verified.
- BL0942 metering live but **uncalibrated** (~248 V / 50 Hz, ~1 W phantom at no
  load) — needs calibration against a known resistive load if you keep OpenBeken.
- Stock **bootloader untouched** — which is the whole reason the Matter install
  in docs/05 is possible.

## What OpenBeken gave us for the next stage

- `POST /api/flash/<hex-addr>` — writes an arbitrary payload to any flash
  address `>= 0x132000`. This is the write primitive for the Matter install.
- `GET /api/flash/<hex-addr>-<hex-len>` — reads flash back. Used to take the full
  2 MiB backup and to verify every byte written before arming the install.
- `POST /api/reboot` — reboots into the bootloader.
