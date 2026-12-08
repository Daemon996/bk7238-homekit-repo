# 05 — Installing Matter over the air from OpenBeken

This is the novel part. OpenBeken can write arbitrary flash via `/api/flash`, but
it is **not** the thing that applies a new app — the **stock Tuya bootloader**
is, and it only applies images in Tuya's `diff2ya` / `RCZL` container format when
told to by a "manage block" record in flash. So installing Matter meant:

1. Build the Matter app as a conforming `RCZL` container.
2. Write that container into the OTA staging area with `/api/flash`.
3. Write a **manage block** telling the bootloader to apply it.
4. Reboot.

A wrong byte here is not a safe failure — the bootloader writes reconstructed
bytes straight to the live app partition. So the entire apply path was
**validated against the real bootloader code in an emulator** before the device
was touched (below), and a full backup was taken first (docs/07).

## The bootloader apply path (reverse-engineered)

Read from this unit's own bootloader dump (byte-identical to the published stock
dump). The plug's bootloader is Tuya's `diff2ya` applier. Relevant functions
(logical addresses):

| Addr | Role |
|---|---|
| `0x53FC` | boot-time entry: read manage blocks → judge → apply → update block |
| `0x3030` | `__read_manage_block` (validates a 64-byte manage block) |
| `0x2F00` / `0x2FC0` | write/clear a manage block |
| `0x3778` | `judge_ota_info` (locate + parse the diff2ya header) |
| `0x5258` | bare-xz apply (for `PCZL`/`QCZL`/`RCZL` bin types) |
| `0x4ED4` | `compression_run` (the bsdiff+xz reconstruction core) |

At boot it reads word 0 of a fixed globals struct (initialised from flash
`0xBA48`) for the manage-block **stride (0x1000)** and **base (0x1E1000)**.

## Manage block format (64 bytes)

Two slots: **0x1E1000 (slot 0)** and **0x1E2000 (slot 1)**. A block is acted on
only if **all** of:

| Offset | Field | Required value |
|---|---|---|
| `0x00` | magic | `0xABCDDCBA` |
| `0x04` | checksum | byte-sum of bytes `0x08..0x3F` |
| `0x08` | `patchsz` | `header.patch_length + 0x40` |
| `0x0C` | seq | monotonic; higher wins between slots |
| `0x18` | blockid | **must equal the slot index it is stored in** (0 or 1) |
| `0x19` | state | `1` = pending apply (valid range 1..3) |
| `0x1B` | — | `2` (matches every observed real block; `1` aborts) |
| `0x1C` | dst | `0x10000` (logical app base) |
| `0x20` | — | `0x1D2000` (observed in real blocks; stride-aligned) |

The container is expected at `0x1E1000 - roundup(patchsz, 0x1000)`.

We write our block into **slot 1 (0x1E2000)** so OpenBeken's config/data at/near
slot 0 is left alone until the apply actually runs; the newer seq makes slot 1
win.

## Container format (`RCZL`, 64-byte header + payload)

Identical to the format the OpenBeken install used (docs/03), payload swapped for
the Matter app:

- `0x00` `magic_ver` = `0x004D4D4D`
- `0x04` `bin_type`  = `RCZL`
- `0x1C` `bin_start_addr` = `0x40` (payload right after the header)
- `0x28` `step` = `0` (in-place, old/new share base `0x10000`)
- `0x2C` `buf_size` = `0x10000` (record/step size; must be 0x10000-aligned)
- payload = one **bare xz stream**: LZMA2 filter, **dict_size 4096**, **CHECK_CRC32**.
  Both are load-bearing — the device's decoder has a fixed 4 KiB output ring and
  silently rejects a larger dict; anything but CRC32 is refused.

The app bytes must be the **logical** form (what the CPU executes), linked at
`0x10000`. The build output `out/bk7231_bsp.bin` already is; it is asserted
against external SDK anchors (vector[0] = `b .+0x38`, slot 8 = `0xdeadbeef`,
crt0 entry = `mrs r0, apsr`) before wrapping.

`tools/make_matter_ota.py` builds all of this (reusing the container builder and
header logic from wulfftech/tuya-devices-research).

## Pre-flight validation in the emulator

`make_matter_ota.py` drives the **real bootloader code** (`fn 0x53FC`) in the
tuya-devices-research Unicorn harness (`ota_emu.py`) against this unit's actual
2 MiB flash backup, in three scenarios:

1. **Current flash, no pending block** → must change nothing (sanity: a normal
   boot doesn't reinstall). Observed: no app writes, returns an error code.
2. **Container staged, no pending block** → must still change nothing (a
   half-finished upload is safe). Observed: no app writes.
3. **Container + pending block** → must install the app **byte-for-byte** and
   return 0, then flip the manage block to "done" in the other slot — exactly
   as a real apply does.

Only if scenario 3 reconstructs the app exactly (`rc=0`, bytes at `0x10000`
equal the input app) does the tool report `EMULATION PASS`. The flash script
refuses to run otherwise.

Both the OpenBeken test image and the final Matter image passed all three.

## The flash itself

`tools/flash_via_obk.py` then, over OpenBeken's HTTP API:

1. **Pre-checks:** read back bootloader (`0..0x11000`), slot-1 block, and **RF
   cal (0x1E3000)** and assert they match the backup. Abort on any mismatch.
2. **Erase** the Matter data area (`0x1EE000..0x200000`) and verify erased.
3. **Upload** the container to its staging address; **read it all back and
   compare byte-for-byte.** If it differs, stop — nothing is armed, the plug
   still boots OpenBeken.
4. Re-verify RF cal is untouched.
5. **Arm:** write the manage block to slot 1 and read it back to confirm.
6. **Reboot.**

Because arming happens only after a verified upload, an interrupted or corrupted
upload cannot brick the device — it just reboots back into OpenBeken.

## Result observed

After reboot, OpenBeken did **not** return (its HTTP/ping went away and stayed
away) — consistent with the bootloader having replaced the app. The device then
came up as Matter: relay/button/LED worked and the phone saw it over BLE, and it
subsequently paired and announced `_matter._tcp` on the LAN (docs/06).
