# 04 — Building the Matter firmware

## Source

[Sparkleiot/matter_bk7238_plug_sdk](https://github.com/Sparkleiot/matter_bk7238_plug_sdk)
@ `c10b9a828e4e85d34c0b49705451cf5d9b054752` — a BK7238 smart-plug application
built on the Beken ARMINO platform + Quectel's Matter solution, wrapping
`project-chip/connectedhomeip`. The plug example lives at
`connectedhomeip/examples/on-off-plug/beken` and supports 1–4 channels.

We build the **1-channel** variant (this plug is a single outlet).

> The "add Apple HomeKitADK to OpenBeken" route was also prototyped (its mbedTLS
> 2.27 and lwIP mDNS are already in OpenBeken, and ADK bundles its own Ed25519).
> It was shelved because the plug has only ~25 KB free heap and HAP's default IP
> session buffers are 32 KB each — it would need a heavily stripped OpenBeken and
> is unproven on BK7238. Matter was the better route and is what shipped.

## Build environment (Apple-silicon Mac, no Docker)

The SDK builds only on Linux/amd64. Instead of Docker we used **Apple's
`container`** CLI with Rosetta:

```sh
# one-time image (see tools/env/Dockerfile)
cd tools/env && container build --arch amd64 -t bkbuild:latest .

# build the 1-channel plug
container run --rm --arch amd64 --rosetta -c 6 -m 10G \
  -v "$PWD/matter:/work/matter" -w /work/matter bkbuild:latest \
  bash -c 'git config --global --add safe.directory "*"; \
           pip3 install -q jinja2 lark stringcase click coloredlogs; \
           ./build.sh r FGM842D R01 V01 PLUG 1'
```

Build gotchas found:
- **Toolchain extraction:** extract the bundled `*.tar.xz` / `*.tar.bz2`
  toolchains *inside* the container and copy into the mount — extracting onto
  the virtiofs bind mount hit permission errors.
- **git-lfs:** the SDK uses LFS for prebuilt libs and ZAP binaries. Clone and
  `git lfs pull` *inside* the container.
- **Pigweed env stub:** the connectedhomeip build imports
  `//build_overrides/pigweed_environment.gni`, normally produced by a pigweed
  bootstrap we don't run. A one-line stub at
  `connectedhomeip/build_overrides/pigweed_environment.gni` is enough for this
  cross build (Beken gcc, no CIPD tools). The file's contents are a single
  comment line.

Build output consumed by the packager: `out/bk7231_bsp.bin` — the bare logical
app, linked at `0x10000`, ~1.07 MiB. It fits the app slot (docs/01).

## Patches applied (see patches/)

| Patch | File | Why |
|---|---|---|
| 0001 | `beken378/func/user_driver/BkDriverFlash.c` | Rewrite the 2 MiB partition table to this plug's real layout: app `0x11000`/`0x11B000`, OTA `0x12C000`, **RF cal `0x1E3000`**. The stock table would have put RF cal elsewhere and the radio would mis-calibrate. |
| 0002 | `examples/on-off-plug/beken/main/Plug.cpp` | Relay/button/LED pins → this board: button `GPIO9`, LED `GPIO8` (relay `GPIO24` already matched). |
| 0003 | `examples/on-off-plug/beken/main/chipinterface.cpp` | Disable `ProductionQrTcpStart()` — a factory-test Wi-Fi scan for an SSID `yourwifi`, not wanted on a real deployment. |
| 0004 | `src/platform/Beken/CHIPDevicePlatformConfig.h` | `CONFIG_ENABLE_BEKEN_DEVICE_INFO 0` — this plug has no programmed Matter factory partition, so fall back to test setup params + the example DAC (VID `0xFFF1`, PID `0x8005`). |

Apply against a fresh checkout of the SDK:

```sh
cd matter_bk7238_plug_sdk
git apply /path/to/patches/0001-partition-table-bneta.patch
git apply /path/to/patches/0002-plug-pins-bneta.patch
git apply /path/to/patches/0003-disable-production-scan.patch
git apply /path/to/patches/0004-use-test-dac-no-factory.patch
# plus create connectedhomeip/build_overrides/pigweed_environment.gni (one comment line)
```

## Attestation and onboarding

With patch 0004, the build uses the connectedhomeip **example** Device
Attestation Certificate and the **standard Matter test onboarding payload**:

- Setup passcode: **20202021**
- Discriminator: **0xF00 (3840)**
- Manual pairing code: **3497-011-2332**

iOS shows an "Uncertified Accessory" prompt for this — expected. It is a test
credential, not a certification (see README safety note).

## What the Matter build does and does not do

- **Does:** relay on/off (Matter On/Off cluster), physical button toggle, LED
  status, BLE commissioning, Wi-Fi operational.
- **Button long-press (5 s):** clears fabrics and reopens the commissioning
  window. Three power-cycles within 30 s does the same.
- **Does not:** expose BL0942 energy metering to Matter (the plug app here does
  not wire metering into an Electrical Measurement cluster in a way Apple Home
  surfaces), and the **OTA requestor is disabled** (`chip_enable_ota_requestor
  = false`) — so there is no Matter-side update path. See docs/07.
