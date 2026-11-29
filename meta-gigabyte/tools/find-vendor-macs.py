#!/usr/bin/env python3
"""Find the Gigabyte/Avocent BMC MAC-address record in a full 32 MiB vendor
flash dump (the 'mtd4' MAC partition that dsconfigure.sh maintains).

Record layout (16 bytes at the start of an erase block):
    MAC0[6] flags0[2]  MAC1[6] flags1[2]
    entry 0 = shared NIC (NC-SI, OpenBMC eth0), entry 1 = dedicated (eth1)
    flags: 00 00 disabled, 10 21 NC-SI enabled, 01 01 dedicated enabled

    find-vendor-macs.py vendor-full-flash.bin
"""
import sys

FLAGS = {b'\x00\x00', b'\x10\x21', b'\x01\x01'}

def fmt(m):
    return ':'.join('%02x' % b for b in m)

d = open(sys.argv[1], 'rb').read()
hits = 0
for off in range(0, len(d), 0x1000):
    r = d[off:off + 16]
    m0, f0, m1, f1 = r[0:6], r[6:8], r[8:14], r[14:16]
    if f0 not in FLAGS or f1 not in FLAGS:
        continue
    if m0 in (b'\x00' * 6, b'\xff' * 6) or m1 in (b'\x00' * 6, b'\xff' * 6):
        continue
    if m0[0] & 1 or m1[0] & 1:          # multicast bit -> not a NIC MAC
        continue
    if m0[:3] != m1[:3]:                # both from the same vendor OUI
        continue
    hits += 1
    default = m0 == bytes.fromhex('00c0a8123456')
    print('offset 0x%07x: eth0(NC-SI)=%s [%s]  eth1(dedicated)=%s [%s]%s' % (
        off, fmt(m0), f0.hex(), fmt(m1), f1.hex(),
        '  <- Avocent placeholder, use the board label' if default else ''))
if not hits:
    print('no MAC record found; use the MACs printed on the board / vendor web UI')
else:
    print('\nOn OpenBMC:  md90-set-mac <eth0 MAC> <eth1 MAC>  then reboot')
