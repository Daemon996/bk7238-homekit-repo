#!/usr/bin/env python3
"""Stage the Matter container on the Bneta plug through OpenBeken's own
api/flash endpoint, verifying every step by read-back, then arm the Tuya
bootloader's install block and reboot. Stops at the first mismatch.
Nothing is armed until the container has been verified byte-for-byte."""
import hashlib, json, os, sys, time, urllib.request

# The OpenBeken plug's base URL. Override with PLUG_HOST, e.g.
#   PLUG_HOST=http://192.168.1.50 python flash_via_obk.py <ota-dir> <backup.bin>
HOST = os.environ.get("PLUG_HOST", "http://192.168.10.148")
OUT = sys.argv[1]           # matter-ota dir (container.bin, mag_sector.bin, plan.json)
BACKUP = sys.argv[2]
plan = json.load(open(f"{OUT}/plan.json"))
assert plan.get("emulation_pass") is True, "emulation did not pass"
blob = open(f"{OUT}/container.bin", "rb").read()
mag = open(f"{OUT}/mag_sector.bin", "rb").read()
backup = open(BACKUP, "rb").read()
stage = int(plan["stage_addr"], 16)
mag_addr = int(plan["mag_addr"], 16)
assert hashlib.sha256(blob).hexdigest() == plan["blob_sha256"]
assert hashlib.sha256(mag).hexdigest() == plan["mag_sector_sha256"]


def get(path, timeout=30):
    return urllib.request.urlopen(HOST + path, timeout=timeout).read()


def read_flash(addr, n):
    out = bytearray()
    while n:
        k = min(n, 0x10000)
        for t in range(4):
            try:
                d = get(f"/api/flash/{addr:x}-{k:x}")
                if len(d) == k:
                    break
            except Exception:
                time.sleep(1)
        else:
            raise SystemExit(f"read failed at 0x{addr:x}")
        out += d; addr += k; n -= k
    return bytes(out)


def write_flash(addr, data):
    req = urllib.request.Request(f"{HOST}/api/flash/{addr:x}", data=data, method="POST",
                                 headers={"Content-Type": "application/octet-stream",
                                          "Content-Length": str(len(data))})
    r = json.loads(urllib.request.urlopen(req, timeout=300).read())
    if r.get("size") != len(data):
        raise SystemExit(f"write at 0x{addr:x} reported {r}, expected size {len(data)}")


def step(msg):
    print(f"\n== {msg}", flush=True)


step("1. pre-checks")
info = json.loads(get("/api/info"))
print("plug:", {k: info.get(k) for k in ("build", "chipset", "mac", "uptime_s") if k in info})
assert read_flash(0, 0x11000) == backup[:0x11000], "bootloader differs from backup"
assert read_flash(0x1E2000, 0x1000) == backup[0x1E2000:0x1E3000], "slot-1 manage block changed"
assert read_flash(0x1E3000, 0x1000) == backup[0x1E3000:0x1E4000], "RF calibration differs"
print("bootloader, slot-1 block and RF calibration match the backup")

step("2. wipe Matter data area 0x1EE000-0x200000")
write_flash(0x1EE000, b"\xff" * 0x12000)
assert read_flash(0x1EE000, 0x12000) == b"\xff" * 0x12000, "wipe verify failed"
print("verified erased")

step(f"3. upload container ({len(blob)} bytes) to 0x{stage:x}")
t = time.time()
write_flash(stage, blob)
print(f"uploaded in {time.time()-t:.1f}s; reading back...")
rb = read_flash(stage, len(blob))
if rb != blob:
    i = next(i for i in range(len(blob)) if rb[i] != blob[i])
    raise SystemExit(f"CONTAINER VERIFY FAILED at +0x{i:x} -- not arming. Plug still boots OpenBeken.")
print("container verified byte-for-byte (sha256 %s)" % hashlib.sha256(rb).hexdigest()[:16])
assert read_flash(0x1E3000, 0x1000) == backup[0x1E3000:0x1E4000], "RF calibration changed!"

step(f"4. arm install block at 0x{mag_addr:x}")
write_flash(mag_addr, mag)
assert read_flash(mag_addr, 0x1000) == mag, "MAG VERIFY FAILED"
print("install block verified:", mag[:64].hex())

step("5. reboot")
try:
    urllib.request.urlopen(urllib.request.Request(HOST + "/api/reboot", data=b"", method="POST"), timeout=10).read()
except Exception as e:
    print("reboot request:", e)
print("reboot requested; bootloader should now install Matter (OpenBeken will be gone)")
