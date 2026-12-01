#!/usr/bin/env python3
"""Build the raw KERNELA/KERNELB blob for the Huawei AP6050DN (used by sysupgrade).

Usage: huawei-kernel-blob.py <kernel-uImage> <A|B> <out>

Layout: page 0 (2048 bytes) = Huawei header, uImage from 0x800 (bank patched into the command line).
Header: [0]=3, [4]=crc32(hdr[0x80:0xc8]) (LE); from 0x80 three 24-byte entries:
(0x80000003, 1, kernel size, crc32 of the padded uImage) followed by two fixed entries.
"""
import sys, struct, zlib
kern, bank, out = sys.argv[1:4]
k = bytearray(open(kern, "rb").read())
assert struct.unpack(">I", k[:4])[0] == 0x27051956
k = k[: 64 + struct.unpack_from(">I", k, 12)[0]]
old = b"ubi.mtd=ROOTFSA"
assert k.count(old) == 1
if bank == "B":
    k = k.replace(old, b"ubi.mtd=ROOTFSB")
struct.pack_into(">I", k, 24, zlib.crc32(bytes(k[64:])) & 0xffffffff)
struct.pack_into(">I", k, 4, 0)
struct.pack_into(">I", k, 4, zlib.crc32(bytes(k[:64])) & 0xffffffff)
k += b"\0" * ((-len(k)) % 4)
hdr = bytearray(2048)
struct.pack_into("<I", hdr, 0, 3)
e = struct.pack("<IIII", 0x80000003, 1, len(k), zlib.crc32(bytes(k)) & 0xffffffff) + bytes(8)
e += bytes.fromhex("04000080a2090000a0b31800fd427b64") + bytes(8)
e += bytes.fromhex("06000000b90c0000060500001cb65d4a")
hdr[0x80:0x80 + len(e)] = e
struct.pack_into("<I", hdr, 4, zlib.crc32(bytes(hdr[0x80:0xc8])) & 0xffffffff)
blob = bytes(hdr) + bytes(k)
blob += b"\xff" * ((-len(blob)) % 2048)
open(out, "wb").write(blob)
