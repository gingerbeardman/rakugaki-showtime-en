#!/usr/bin/env python3
"""Write a PPF 3.0 patch from two raw 2352-byte-sector images of the same size, and check it.

    tools/make_ppf.py "Rakugaki Showtime (Japan).bin" english.bin rakugaki-showtime-en.ppf

A PPF holds only the changed bytes and where they go, so unlike the xdelta it also applies to an
image that differs from the Redump one in other places. The EDC/ECC of every changed sector is
written whole, so those sectors come out right even where the image's own were wrong.

The patch has PPF's block check on: patchers that honour it refuse a file whose volume descriptor
(sector 16) isn't this disc's, such as an .iso.
"""
import struct
import sys

SECTOR = 2352
EDC = 2072                  # Mode 2 Form 1: EDC and ECC fill the sector from here
CHECK_AT, CHECK_LEN = 0x9320, 1024
DESCRIPTION = b"Rakugaki Showtime - English patch"


def changed_runs(old, new):
    """(offset in sector, bytes) for each run to write."""
    if (old[15], new[15]) != (2, 2) or new[18] & 0x20:
        raise SystemExit("a changed sector is not Mode 2 Form 1")
    want = [i >= EDC or old[i] != new[i] for i in range(SECTOR)]
    i = 0
    while i < SECTOR:
        if not want[i]:
            i += 1
            continue
        start = i
        while i < SECTOR and want[i] and i - start < 255:
            i += 1
        yield start, new[start:i]


def build(old_path, new_path):
    out, sectors, pos = bytearray(), 0, 0
    with open(old_path, "rb") as f, open(new_path, "rb") as g:
        f.seek(CHECK_AT)
        check = f.read(CHECK_LEN)
        f.seek(0)
        while True:
            a, b = f.read(SECTOR), g.read(SECTOR)
            if len(a) != len(b) or len(a) not in (0, SECTOR):
                raise SystemExit("the images must be the same size, in whole 2352-byte sectors")
            if not a:
                break
            if a != b:
                sectors += 1
                for start, data in changed_runs(a, b):
                    out += struct.pack("<QB", pos + start, len(data)) + data
            pos += SECTOR
    # Method 2 is PPF 3.0; then: image type BIN, block check on, no undo data, one spare byte.
    head = b"PPF30\x02" + DESCRIPTION.ljust(50) + bytes((0, 1, 0, 0)) + check
    return head + bytes(out), len(head), sectors


def verify(patch, start, old_path, new_path):
    """Apply the patch to the original, in memory, and compare with the English image."""
    with open(old_path, "rb") as f:
        image = bytearray(f.read())
    while start < len(patch):
        at, n = struct.unpack_from("<QB", patch, start)
        image[at:at + n] = patch[start + 9:start + 9 + n]
        start += 9 + n
    with open(new_path, "rb") as f:
        return image == f.read()


def main():
    if len(sys.argv) != 4:
        raise SystemExit(__doc__)
    old, new, out = sys.argv[1:]
    patch, start, sectors = build(old, new)
    if not verify(patch, start, old, new):
        raise SystemExit("the patch does not give the English image")
    with open(out, "wb") as f:
        f.write(patch)
    print(f"{out}: {len(patch)} bytes, {sectors} sectors")


if __name__ == "__main__":
    main()
