#!/usr/bin/env python3
"""Package a BK7238 app (logical, linked at 0x10000) for the Bneta plug's Tuya
diff2ya bootloader, and validate the whole boot-time install path in the
tuya-flash Unicorn harness before anything touches the plug.

What the bootloader does at boot (reverse-engineered from the plug's own
bootloader, identical to the stock dump the harness uses):
  * manage blocks ("mag", 64 bytes) live at 0x1E1000 (slot 0) and 0x1E2000
    (slot 1). A block is acted on only if magic == 0xABCDDCBA, word[1] ==
    byte-sum of bytes 8..63, byte[0x18] == its slot, byte[0x19] in 1..3.
  * the container sits at 0x1E1000 - roundup(mag[8], 0x1000) (mag[8] =
    header.patch_length + 0x40); mag[0x1C] is the logical destination (0x10000).
  * bin_type PCZL/QCZL/RCZL -> fn 0x5258 (bare-xz apply), else bsdiff path.

We write the pending block into slot 1 (0x1E2000) so OpenBeken's config sector
at 0x1E1000 survives if the install never starts.

Usage: python make_matter_ota.py APP.bin BACKUP_2M.bin OUTDIR [--no-emulate]
"""
import json, os, struct, sys, hashlib

# A local checkout of https://github.com/wulfftech/tuya-devices-research is
# required (CC BY-NC 4.0, see NOTICE). Point TUYA_FLASH_TOOLS at its tools/ dir.
TOOLS = os.environ.get("TUYA_FLASH_TOOLS", os.path.expanduser("~/tuya-flash/repo/tools"))
sys.path.insert(0, TOOLS)
from build_m3_openbeken_image import assert_app_anchors, build_container  # noqa: E402

MAG_MAGIC = 0xABCDDCBA
MAG_BASE, STRIDE = 0x1E1000, 0x1000
SLOT = 1
APP_PHYS_START, APP_PHYS_END = 0x11000, 0x12C000
OBK_MIN_WRITE = 0x132000          # OpenBeken's api/flash refuses lower addresses
DST_LOGICAL = 0x10000
FN_BOOT_OTA = 0x53FC              # bootloader: judge_ota_info -> apply -> mag update
GETCTX_GLOBAL = 0x00400100        # .data copied from flash 0xBA48: {stride, mag base}


def roundup(x, a):
    return (x + a - 1) // a * a


def build_mag(patchsz, seq, slot):
    m = bytearray(64)
    struct.pack_into("<I", m, 0x00, MAG_MAGIC)
    struct.pack_into("<I", m, 0x08, patchsz)
    struct.pack_into("<I", m, 0x0C, seq)
    m[0x18] = slot          # blockid: must equal the slot it is stored in
    m[0x19] = 1             # state: 1 = pending apply (as the stock app writes it)
    m[0x1A] = 0             # 0 -> container address derived from mag base
    m[0x1B] = 2             # same as every observed block (1 would abort with -6)
    struct.pack_into("<I", m, 0x1C, DST_LOGICAL)
    struct.pack_into("<I", m, 0x20, 0x1D2000)   # copied from observed blocks; stride-aligned
    struct.pack_into("<I", m, 0x04, sum(m[8:64]))
    return bytes(m)


def mag_ok(b, slot):
    return (struct.unpack_from("<I", b, 0)[0] == MAG_MAGIC and
            struct.unpack_from("<I", b, 4)[0] == sum(b[8:64]) and
            b[0x18] == slot and 1 <= b[0x19] <= 3)


def emulate(backup, staged, app, label, max_insns=900_000_000):
    """staged: dict physical_addr -> bytes written on top of the backup's data area."""
    from ota_emu import Harness
    h = Harness(verbose=False)
    # data area of the real plug (plain, not CRC-interleaved) at its physical addresses
    h.uc.mem_write(0x12C000, backup[0x12C000:0x200000])
    for a, b in staged.items():
        h.uc.mem_write(a, b)
    h.uc.mem_write(GETCTX_GLOBAL, struct.pack("<II", STRIDE, MAG_BASE))
    before = bytes(h.uc.mem_read(DST_LOGICAL, len(app)))
    rc = h.call(FN_BOOT_OTA, [0], max_insns=max_insns)
    stopped = h.log_lines and "stopped at pc=" in h.log_lines[-1]
    after = bytes(h.uc.mem_read(DST_LOGICAL, len(app)))
    app_writes = [(hex(d), len(b)) for d, b in h.flash_writes if DST_LOGICAL <= d < 0x12C000]
    mag_writes = [(hex(d), b[:0x20].hex()) for d, b in h.flash_writes if MAG_BASE <= d < MAG_BASE + 2 * STRIDE]
    other = [(hex(d), len(b)) for d, b in h.flash_writes
             if not (DST_LOGICAL <= d < 0x12C000 or MAG_BASE <= d < MAG_BASE + 2 * STRIDE)]
    res = {"label": label, "rc": rc - (1 << 32) if rc & 0x80000000 else rc, "stopped_max_insns": bool(stopped),
           "app_region_changed": before != after, "app_installed_exactly": after == app,
           "n_app_writes": len(app_writes), "mag_writes": mag_writes, "other_writes": other,
           "log_tail": [l for l in h.log_lines if l.startswith("LOG")][-12:]}
    return res


def main():
    app_path, backup_path, outdir = sys.argv[1:4]
    do_emu = "--no-emulate" not in sys.argv
    os.makedirs(outdir, exist_ok=True)
    app = open(app_path, "rb").read()
    backup = open(backup_path, "rb").read()
    assert len(backup) == 0x200000
    assert_app_anchors(app)

    # app must fit the bootloader's app partition (stored CRC-interleaved: 34/32)
    app_phys_end = APP_PHYS_START + (len(app) + 31) // 32 * 34
    assert app_phys_end <= APP_PHYS_END, "app too big: phys end 0x%x" % app_phys_end

    cont = build_container(app)
    patch_length = struct.unpack_from("<I", cont, 0x20)[0]
    patchsz = patch_length + 0x40
    stage = MAG_BASE - roundup(patchsz, STRIDE)
    assert stage >= OBK_MIN_WRITE, "container too big for OBK-writable area: 0x%x" % stage
    assert stage >= app_phys_end, "container would overlap the app being written"
    assert stage + len(cont) <= MAG_BASE

    # sector-padded staging blob, exactly what OBK's store_sector will leave in flash
    blob = cont + b"\xff" * (roundup(len(cont), STRIDE) - len(cont))
    # current slot-1 sequence, so ours is strictly newer
    cur1 = backup[MAG_BASE + STRIDE:MAG_BASE + STRIDE + 64]
    seq = struct.unpack_from("<I", cur1, 0x0C)[0] + 1 if struct.unpack_from("<I", cur1, 0)[0] == MAG_MAGIC else 1
    mag = build_mag(patchsz, seq, SLOT)
    assert mag_ok(mag, SLOT)
    mag_sector = mag + b"\xff" * (STRIDE - 64)
    mag_addr = MAG_BASE + SLOT * STRIDE

    open(os.path.join(outdir, "container.bin"), "wb").write(blob)
    open(os.path.join(outdir, "mag_sector.bin"), "wb").write(mag_sector)
    plan = {
        "app": app_path, "app_len": len(app), "app_sha256": hashlib.sha256(app).hexdigest(),
        "app_phys_end": hex(app_phys_end),
        "container_len": len(cont), "container_sha256": hashlib.sha256(cont).hexdigest(),
        "patch_length": hex(patch_length), "mag_patchsz": hex(patchsz),
        "stage_addr": hex(stage), "stage_len_padded": hex(len(blob)),
        "stage_end": hex(stage + len(blob)), "headroom_vs_app": hex(stage - app_phys_end),
        "mag_addr": hex(mag_addr), "mag_hex": mag.hex(), "mag_seq": seq,
        "blob_sha256": hashlib.sha256(blob).hexdigest(),
        "mag_sector_sha256": hashlib.sha256(mag_sector).hexdigest(),
    }
    print(json.dumps(plan, indent=1))

    if do_emu:
        # 1) control: the plug as it is now must NOT install anything
        r0 = emulate(backup, {}, app, "control: current flash, no pending block", max_insns=50_000_000)
        print(json.dumps(r0, indent=1))
        assert not r0["app_region_changed"], "control run changed the app region!"
        # 2) staged container only (upload done, block not yet written): still nothing
        r1 = emulate(backup, {stage: blob}, app, "container staged, no pending block", max_insns=50_000_000)
        print(json.dumps(r1, indent=1))
        assert not r1["app_region_changed"], "container alone triggered an install!"
        # 3) full: container + pending block in slot 1
        r2 = emulate(backup, {stage: blob, mag_addr: mag_sector}, app, "container + pending block")
        print(json.dumps(r2, indent=1))
        plan["emulation"] = [r0, r1, r2]
        ok = r2["app_installed_exactly"] and r2["rc"] == 0 and not r2["stopped_max_insns"]
        plan["emulation_pass"] = ok
        print("EMULATION", "PASS" if ok else "FAIL")
    json.dump(plan, open(os.path.join(outdir, "plan.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
