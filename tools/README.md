# tools

Two scripts that turn a built Matter app into a wireless install, plus the build
container.

## Prerequisites

- **Python 3** with `unicorn` (and `capstone` is handy for poking at the
  bootloader) in a venv:
  ```sh
  python3 -m venv venv && ./venv/bin/pip install unicorn capstone
  ```
- A local checkout of **wulfftech/tuya-devices-research**
  (`git clone`, @ commit in [../NOTICE](../NOTICE)). `make_matter_ota.py` imports
  its `tools/ota_emu.py` (the bootloader emulator) and its container/header
  builders. Point an env var at it:
  ```sh
  export TUYA_FLASH_TOOLS=/path/to/tuya-devices-research/tools
  ```
  NOTE: that project is **CC BY-NC 4.0** — non-commercial use only.
- The **full 2 MiB flash backup** of your plug (`full_2M_backup.bin`), read out
  over OpenBeken beforehand (docs/07). Needed as the emulator's ground truth.
- The plug running **OpenBeken**, reachable over HTTP.

## 1. `make_matter_ota.py` — build + validate the container

```sh
./venv/bin/python make_matter_ota.py \
    /path/to/out/bk7231_bsp.bin \
    /path/to/full_2M_backup.bin \
    ./out-ota
```

Builds the `RCZL` container and the manage block, writes them to `./out-ota/`
(`container.bin`, `mag_sector.bin`, `plan.json`), and runs the **real bootloader
code** in the Unicorn emulator against your backup in three scenarios. It prints
`EMULATION PASS` only if the container installs the app byte-for-byte with the
pending block and does nothing without it.

`--no-emulate` skips validation (not recommended).

## 2. `flash_via_obk.py` — stage, verify, arm, reboot

```sh
PLUG_HOST=http://<plug-ip> ./venv/bin/python flash_via_obk.py ./out-ota /path/to/full_2M_backup.bin
```

Refuses to run unless `plan.json` says `emulation_pass: true`. Then: pre-checks
(bootloader / slot-1 block / **RF cal** match the backup) → erase+verify Matter
area → upload container → **read back and compare byte-for-byte** → re-verify RF
cal → arm the manage block (slot 1) → reboot. It arms *only after* a verified
upload, so an interrupted upload reboots back into OpenBeken rather than bricking.

## 3. `env/Dockerfile` — the build image

Ubuntu 22.04 (amd64) with the toolchain deps. Built and run via Apple's
`container` CLI with `--rosetta` on Apple silicon; a normal `docker build` works
too. See [../docs/04-matter-build.md](../docs/04-matter-build.md).

## Safety

These write to flash over the network. Read [../docs/05-wireless-install.md](../docs/05-wireless-install.md)
and [../docs/07-recovery.md](../docs/07-recovery.md) first. Have the UART fallback
and the backup ready before you arm anything.
