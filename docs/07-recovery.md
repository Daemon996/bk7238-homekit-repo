# 07 — Backup, recovery, and the UART fallback

## The backup — take it first, keep it off GitHub

Before any Matter work, a **full 2 MiB flash image** was read out over
OpenBeken's `GET /api/flash/<addr>-<len>` and saved locally as
`full_2M_backup.bin`.

> This file contains the device's **Tuya KV store**, which holds its
> cloud-issued key material (`uuid`, `localKey`, PSK). It is **git-ignored** and
> must never be committed or shared. Keep it somewhere safe and private — it is
> your only way to restore the unit to exactly its pre-Matter state.

Note: there is **no over-the-air flash *read*** of a stock unit — the backup was
only possible because OpenBeken was already on and serving `/api/flash`. On a
stock unit, a true backup needs UART.

## No wireless path remains after Matter

The wireless install relied on OpenBeken's `/api/flash` write endpoint. The
Matter firmware does not expose that, and this build has the **Matter OTA
requestor disabled**. So once Matter is on, further firmware changes need one of:

- **UART** (below), or
- a rebuild that **enables Matter OTA** and an OTA provider — but that first
  update still has to get on somehow (i.e. UART once).

Plan on UART for the next change.

## UART recovery / reflash

Fully reversible, and the only route that doesn't depend on whatever firmware is
currently running.

**You need:** a **3.3 V** USB-to-serial adapter (CH340 or CP2102). **Not 5 V** —
5 V can kill the BK7238.

**Mains safety:** the plug must be **unplugged from mains the entire time the
case is open.** Mains voltages are lethal. Do not power it from the wall and
probe it at the same time.

**Wiring:** adapter GND→board GND, adapter TX→board RX, adapter RX→board TX,
adapter 3V3→board 3V3 (power the board from the adapter's 3.3 V while flashing).
The pads are on the module edge.

**Tools:** `bk7231tools` / the Beken UART flasher, or the serial route documented
in wulfftech/tuya-devices-research (`FLASHING.md`). To restore: write
`full_2M_backup.bin` back. To put Matter/OpenBeken on a fresh unit over UART:
flash the `*_QIO_*.bin` image.

Catching the bootloader on this chip usually means starting the flasher and then
applying power (or tapping CEN) so it connects during the boot-ROM window.

## Failure modes to recognise (from the OTA tooling's experience)

- **Bricked:** no ARP, no ping, nothing on the network. Usually a *truncated*
  transfer. UART only. The verify-before-arm flow in `flash_via_obk.py` is
  specifically designed to avoid this.
- **Wedged:** host pings, but no management surface. A *completed* apply whose
  post-boot transition didn't finish. Also UART.

Either way: unplug from mains, open the case, UART, write the backup.
