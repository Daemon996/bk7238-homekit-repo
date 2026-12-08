# patches

Unified diffs against **Sparkleiot/matter_bk7238_plug_sdk** @
`c10b9a828e4e85d34c0b49705451cf5d9b054752` (see [../NOTICE](../NOTICE)). They
adapt the stock 1-channel BK7238 plug build to the Bneta `PLUG_M_SY_V1.1` board.

| Patch | Target | Change |
|---|---|---|
| `0001-partition-table-bneta.patch` | `beken378/func/user_driver/BkDriverFlash.c` | 2 MiB partition table → this plug's layout: app `0x11000`/len `0x11B000`, OTA `0x12C000`/len `0xB5000`, **RF cal `0x1E3000`**. |
| `0002-plug-pins-bneta.patch` | `connectedhomeip/examples/on-off-plug/beken/main/Plug.cpp` | Button `GPIO6→GPIO9`, LED `GPIO22→GPIO8` (relay `GPIO24` unchanged). |
| `0003-disable-production-scan.patch` | `connectedhomeip/examples/on-off-plug/beken/main/chipinterface.cpp` | Comment out `ProductionQrTcpStart()` (factory-test Wi-Fi scan). |
| `0004-use-test-dac-no-factory.patch` | `connectedhomeip/src/platform/Beken/CHIPDevicePlatformConfig.h` | `CONFIG_ENABLE_BEKEN_DEVICE_INFO 0` → test setup params + example DAC. |

## Apply

```sh
git clone https://github.com/Sparkleiot/matter_bk7238_plug_sdk.git
cd matter_bk7238_plug_sdk
git checkout c10b9a828e4e85d34c0b49705451cf5d9b054752
git lfs pull

for p in 0001 0002 0003 0004; do git apply /path/to/patches/$p-*.patch; done

# plus one stub file the cross build needs (not a patch, just create it):
printf '# stub: cross build uses Beken gcc, no CIPD tools\n' \
    > connectedhomeip/build_overrides/pigweed_environment.gni
```

Then build per [../docs/04-matter-build.md](../docs/04-matter-build.md).

## Important

The RF-calibration address in patch 0001 (`0x1E3000`) was confirmed on **this
unit** by dumping flash. **Re-verify it on your own unit** before flashing — a
wrong RF-cal address means the radio calibrates against garbage. The pin map in
0002 is specific to board silkscreen `PLUG_M_SY_V1.1`.
