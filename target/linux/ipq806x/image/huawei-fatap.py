#!/usr/bin/env python3
"""Build a Huawei "FatAP" container for the AP6050DN.

Usage: huawei-fatap.py <vendor-fatap.bin> <kernel-uImage> <rootfs-ubi> <A|B> <out.bin>

Layout: [0x20 header][rootfs UBI][kernel uImage][bios][trailer]. The bios part and the trailer
(model strings, magic) are copied from the vendor image supplied by the user (not
redistributable). The boot bank is patched into the kernel command line
(ubi.mtd=ROOTFSA/B), the uImage CRCs are recomputed, then the sizes and the APP CRC
(zlib.crc32 over [0x20 : CRC field]) in the trailer are updated.
"""
import sys, struct, zlib
stock, kern, ubi, bank, out = sys.argv[1:6]
assert bank in ("A", "B")
d = open(stock, "rb").read()
CRCOFF = 0x1bf5428
rfs, ks, bs = (struct.unpack_from("<I", d, CRCOFF + o)[0] for o in (8, 4, 0xc))
tr_off = 0x20 + rfs + ks + bs
assert CRCOFF - tr_off == 0x79c, "not the expected AP6050DN V200R019C00SPC909 vendor image"
header = d[:0x20]
bios = d[0x20 + rfs + ks: tr_off]
trailer = bytearray(d[tr_off:])

k = bytearray(open(kern, "rb").read())
assert struct.unpack(">I", k[:4])[0] == 0x27051956, "not a uImage"
k = k[: 64 + struct.unpack_from(">I", k, 12)[0]]          # strip the fake header appended for sysupgrade
old = b"ubi.mtd=ROOTFSA"
assert k.count(old) == 1, "command line marker not unique"
if bank == "B":
    k = k.replace(old, b"ubi.mtd=ROOTFSB")
struct.pack_into(">I", k, 24, zlib.crc32(bytes(k[64:])) & 0xffffffff)
struct.pack_into(">I", k, 4, 0)
struct.pack_into(">I", k, 4, zlib.crc32(bytes(k[:64])) & 0xffffffff)
k += b"\0" * ((-len(k)) % 4)

rootfs = open(ubi, "rb").read()
new = bytearray(header + rootfs + k + bios + trailer)
t = 0x20 + len(rootfs) + len(k) + len(bios)
struct.pack_into("<I", new, t + 0x7a0, len(k))
struct.pack_into("<I", new, t + 0x7a4, len(rootfs))
struct.pack_into("<I", new, t + 0x7a8, len(bios))
struct.pack_into("<I", new, t + 0x79c, zlib.crc32(bytes(new[0x20:t + 0x79c])) & 0xffffffff)
assert len(new) % 4 == 0
open(out, "wb").write(new)
