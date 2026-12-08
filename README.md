# Bneta BK7238 smart plug → Apple Home (Matter), no bridge, flashed over the air

This repository documents converting a **Bneta IO-WIFI-PlugSA** (a Tuya-based
16 A South-African 3-pin smart plug, board silkscreen `PLUG_M_SY_V1.1`) from
Tuya's cloud firmware to **native Matter**, so it pairs directly into **Apple
Home with no hub-side bridge** (an Apple TV / HomePod acts only as the standard
Matter controller, as it does for any Matter accessory).

The module is a **Beken BK7238** (Tuya `T1-2S-NL`, 2 MiB flash, 2.4 GHz-only).
Energy metering is a **BL0942** on UART1.

The whole conversion was done **without opening the case** — every flash step
went over Wi-Fi. The last hop (OpenBeken → Matter) required reverse-engineering
how the stock Tuya bootloader decides to apply an update, then driving that path
from OpenBeken's own flash-write endpoint. The install was validated against the
real bootloader code in an emulator before anything was written to the device.

> **Status:** done and working. The plug is paired in Apple Home and controllable.
> See [docs/06-pairing.md](docs/06-pairing.md).

---

## The path taken

```
Stock Tuya firmware
   │  (owner's own cloud keys, extracted from the Smart Life app — see docs/02)
   ▼
OpenBeken (OpenBK7238 1.18.318)      ← local control, web UI, BL0942 metering
   │  (wireless, via wulfftech/tuya-devices-research LAN-OTA tooling)
   ▼
Matter on-off-plug firmware           ← native Apple Home, no bridge
      (Sparkleiot/Quectel BK7238 Matter SDK, repatched for this board)
      wireless install via the Tuya bootloader's own diff2ya/RCZL path,
      driven from OpenBeken's /api/flash endpoint — see docs/05
```

Two separate reflashes, two different mechanisms. If you only want local control
and don't care about Apple Home, **stop at OpenBeken** — it is far simpler and
reversible, and gives you metering that Matter here does not expose.

---

## What's in here

| Path | What it is |
|---|---|
| [docs/](docs/) | The full write-up, one stage per file |
| [patches/](patches/) | The exact source changes to the Matter SDK for this board (unified diffs) |
| [tools/make_matter_ota.py](tools/make_matter_ota.py) | Wrap the built app as a Tuya `RCZL` container **and validate the install in an emulator** before flashing |
| [tools/flash_via_obk.py](tools/flash_via_obk.py) | Stage + verify + arm + reboot, over OpenBeken's HTTP API |
| [tools/env/Dockerfile](tools/env/Dockerfile) | The Linux/amd64 build container used on an Apple-silicon Mac |

## What is **deliberately not** in here

- **No device keys.** The Tuya `localKey`/`secKey` and the decoded KV store are
  the owner's device credentials; they are never committed. docs/02 describes
  *how* they were obtained, not the values.
- **No full flash dump.** `full_2M_backup.bin` contains the device's Tuya key
  material in its KV partition — keep it, but keep it off GitHub.
- **No vendored upstream trees.** The OpenBeken, Beken/Quectel Matter SDK, and
  tuya-devices-research sources are large and separately licensed; we reference
  them by commit (see [NOTICE](NOTICE)) and ship only our own diffs and tools.

---

## Reusing this on another identical unit

Everything here assumes a **second unit still running OpenBeken**. The wireless
Matter install depends on OpenBeken's `/api/flash` write endpoint being present;
once Matter is on, that endpoint is gone and further updates need UART (see
[docs/07-recovery.md](docs/07-recovery.md)). Re-verify the pin map per unit — the
board silkscreen must read `PLUG_M_SY_V1.1`; a different board can differ.

## Safety and legitimacy

This is the owner reflashing their own hardware. The Tuya LAN-OTA path is reached
with the owner's own cloud-issued key; the BK7238 bootloader has no code signing,
so `fileHmac` is an integrity check, not an authentication wall (see docs/05). The
Matter build uses Matter's **public test** attestation certificate and test
onboarding code — fine for a personal device that can only be paired while
someone physically holds its button, but it is **not a certified product**. Do
not redistribute it as one.

Mains voltages are lethal. If you fall back to UART, the plug must be unplugged
from mains the entire time the case is open. See [docs/07-recovery.md](docs/07-recovery.md).

## License

My own code and documentation here are MIT ([LICENSE](LICENSE)). Upstream
projects retain their own licenses — see [NOTICE](NOTICE).
