# 01 — Hardware

## Device

- **Product:** Bneta IO-WIFI-PlugSA — 16 A, South-African 3-pin wall plug.
- **Board silkscreen:** `PLUG_M_SY_V1.1`.
- **Wi-Fi module:** Tuya `T1-2S-NL` = **Beken BK7238**, 2 MiB flash, no flash
  encryption. **2.4 GHz only.**
- **Energy metering:** **BL0942** on UART1 (pins P10/P11).

## Verified pin map (this board)

Determined empirically under OpenBeken (set candidate roles, press/energise,
observe). **Do not assume another board's map** — the Arlec PC191HA that the
tuya-devices-research project documents uses different pins.

| Function | GPIO | Notes |
|---|---|---|
| Relay | **P24** | channel 1; the button-ring indicator LED is hardware-tied to the relay (no GPIO) |
| Button | **P9** | to GND, active-low, internal pull-up |
| Wi-Fi status LED | **P8** | active-low (off = connected under OpenBeken) |
| Metering | BL0942 | UART1, P10/P11 |

These three GPIOs (24/9/8) are what the Matter build is patched to use; the
stock Quectel plug example used GPIO24/GPIO6/GPIO22 for relay/button/LED. See
[patches/0002-plug-pins-bneta.patch](../patches/0002-plug-pins-bneta.patch).

## Flash partition map (as the stock Tuya bootloader expects it)

The BK7238 stores app flash **CRC-interleaved**: 32 data bytes + 2 CRC16 bytes
per 34-byte group. Logical (CPU-visible) offsets are therefore 32/34 of the raw
offsets. The table below is in **logical/partition** addresses.

| Partition | Start | Size | Notes |
|---|---|---|---|
| Bootloader | `0x000000` | 68 KiB | Tuya's diff2ya bootloader — **left untouched throughout** |
| App | `0x011000` | up to `0x12C000` | OpenBeken, then Matter, live here |
| OTA download | `0x12C000` | → `0x1E1000` | staging area for an incoming update container |
| Manage blocks | `0x1E1000`, `0x1E2000` | 4 KiB each | the two "apply this" records the bootloader reads at boot (docs/05) |
| RF calibration | `0x1E3000` | 4 KiB | **factory per-unit radio cal — must be preserved** |
| LittleFS / user / KV | `0x1E4000`+ | | OpenBeken storage; Tuya KV store (device keys) near top |

Key facts that drove the Matter port:
- The Matter SDK's stock 2 MiB table put the app slot, OTA slot and RF cal in
  *different* places. It was repatched to match the layout above so the
  installed image, its OTA staging, and especially the **RF calibration at
  0x1E3000** line up with what this plug's bootloader and radio actually use.
  See [patches/0001-partition-table-bneta.patch](../patches/0001-partition-table-bneta.patch).
- The RF-cal block on this unit is at **0x1E3000**, confirmed by dumping flash
  (a `544c56` / "TLV" magic sits there), not the SDK's default 0x1EE000.

## Network identity (this unit)

- LAN IP under both OpenBeken and Matter: `192.168.10.148`
- MAC: `80:64:7c:4e:a6:f4`
- 2.4 GHz SSID: `Eulogia-2`
