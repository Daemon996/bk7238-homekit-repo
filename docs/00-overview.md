# 00 — Overview and goal

## Goal

Control a Bneta smart plug from **Apple Home without a bridge**, i.e. without
running Homebridge or Home Assistant on an always-on machine. The owner has an
Apple TV and a HomePod, which can serve as the Matter/Thread border + controller
("home hub"), but wanted the plug itself to speak a protocol Apple Home supports
natively.

OpenBeken (the usual Tuya-replacement firmware) does **not** implement HomeKit
or Matter — it integrates with Home Assistant over MQTT, which still needs a
bridge. So OpenBeken alone could not meet the goal.

## Options considered

| Route | Verdict |
|---|---|
| **A. Add Apple HomeKitADK (HAP) to OpenBeken** | Possible but hard: the plug reports only ~25 KB free heap, and HAP's default IP session buffers alone are far larger. Would need a heavily slimmed OpenBeken and is unproven on this chip. Kept as fallback. |
| **B. Replace OpenBeken with native Matter firmware** | Chosen. Sonoff ships Matter on this exact BK7238; a public BK7238 Matter *plug* SDK exists (Sparkleiot/Quectel). Apple Home supports Matter natively, and the owner's Apple TV/HomePod act as the controller. |
| **C. Swap the module for an ESP + HAA** | Most reliable HomeKit route, but a hardware/soldering job. Not needed once B worked. |

Route B was taken. See the remaining docs for each stage.

## Why this was non-trivial

The plug was **already on OpenBeken** (an earlier project). OpenBeken had
replaced the stock Tuya app, but left the **stock Tuya bootloader** in place —
and that bootloader is the only thing that can apply a new app image. It applies
updates in Tuya's own `diff2ya` / `RCZL` container format, triggered by a
"manage block" structure in flash that OpenBeken knows nothing about.

So installing Matter over the air meant:
1. Building the Matter firmware for this board (docs/04).
2. Learning exactly what the stock bootloader checks before it applies an image,
   by reading its disassembly and running it in an emulator against the real
   flash dump (docs/05).
3. Writing the container + the manage block into flash using OpenBeken's
   `/api/flash` endpoint, then rebooting into the bootloader (docs/05).
4. Pairing the result into Apple Home (docs/06).

Every step was validated before committing to it, and a full flash backup was
taken first so the device can always be restored over UART (docs/07).

## Hard constraints discovered

- **BK7238 is 2.4 GHz-only.** Matter commissioning hands the device whatever
  Wi-Fi the *phone* is on; pairing failed until the phone was put on the 2.4 GHz
  SSID. See docs/06.
- **~25 KB free heap** on the plug ruled out the HAP-in-OpenBeken route as a
  first choice.
- **No wireless path remains after Matter.** OpenBeken's `/api/flash` was the
  write primitive; the Matter build here has the OTA requestor disabled. Plan on
  UART for any future change (docs/07).
