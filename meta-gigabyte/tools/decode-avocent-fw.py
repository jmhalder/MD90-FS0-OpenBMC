#!/usr/bin/env python3
"""
Decode the board-wiring tables out of a Gigabyte / Avocent MergePoint EMS
AST2400 BMC firmware image (e.g. 488.bin for the MD90-FS0, 128 MB RAM build).

This is how the GPIO / ADC / fan / I2C assignments used by the OpenBMC
md90-fs0 machine layer were derived.  Re-run it against a different Gigabyte
image to port another board.

Usage:
    decode-avocent-fw.py <rootfs-dir>          # already-extracted squashfs
    decode-avocent-fw.py --image 488.bin       # carve + unsquashfs for you

Needs: python3, pyelftools (optional), unsquashfs (squashfs-tools >= 4.4,
for --image), arm-linux-gnueabi-objdump (optional, for the key->function map).
"""
import argparse
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile

PORTS = [chr(ord('A') + i) for i in range(26)] + ['AA', 'AB']


def gpio_name(n):
    if n >= 224:                      # Avocent numbers SGPIO after on-chip GPIO
        return 'SGPIO%d' % (n - 224)
    return 'GPIO%s%d' % (PORTS[n // 8], n % 8)


def carve(image, outdir):
    d = open(image, 'rb').read()
    # The vendor image is u-boot @0, uImage @0x2c0000, squashfs(3.1) @0x6c0000
    sq = d.find(b'hsqs', 0x400000)
    if sq < 0:
        sys.exit('no squashfs found in image')
    end = len(d) - 0x100              # 0x100 byte signature trailer
    path = os.path.join(outdir, 'rootfs.sqsh')
    open(path, 'wb').write(d[sq:end])
    root = os.path.join(outdir, 'root')
    subprocess.check_call(['unsquashfs', '-q', '-d', root, path])
    return root


def load_tables(root):
    ev = os.path.join(root, 'etc/default/ipmi/evb')
    io = open(os.path.join(ev, 'IO_fl.bin'), 'rb').read()
    ix = open(os.path.join(ev, 'IX_fl.bin'), 'rb').read()
    api = open(os.path.join(ev, 'IO_api.bin'), 'rb').read()
    isf = open(os.path.join(ev, 'IS_fl.bin'), 'rb').read()
    return io, ix, api, isf


def io_classes(io):
    # header: u16 version(3), u16 record-base (0xa2), then 39 x (count,start)
    base = struct.unpack('<H', io[2:4])[0]
    pairs = [struct.unpack('<HH', io[4 + 4 * i:8 + 4 * i]) for i in range(39)]
    def rec(cls, idx):
        c, s = pairs[cls]
        if idx >= c:
            return None
        o = base + 12 * (s + idx)
        return struct.unpack('<6H', io[o:o + 12])
    return pairs, rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('rootfs', nargs='?')
    ap.add_argument('--image')
    a = ap.parse_args()
    tmp = None
    root = a.rootfs
    if a.image:
        tmp = tempfile.mkdtemp()
        root = carve(a.image, tmp)
    if not root:
        ap.error('give a rootfs dir or --image')

    io, ix, api, isf = load_tables(root)
    names = [n.decode() for n in re.findall(rb'G_[A-Za-z0-9_]+', api)]
    pairs, rec = io_classes(io)

    # IO class N holds records for IOAPI "field4"; IX (logical id) classes are
    # IO class + 1  (IX 15 = discrete GPIO, 24 = IRQ, 25 = LED).
    GPIO, IRQ, LED, POWER, KCS, FAN = 14, 23, 24, 18, 2, 13

    print('== On-chip GPIO table (IO class 14, index: pin attr) ==')
    for i in range(pairs[GPIO][0]):
        r = rec(GPIO, i)
        attr = r[2]
        kind = 'out' if attr & 0x08 else 'in'
        print('  [%3d] %-9s attr=0x%04x %s' % (i, gpio_name(r[0]), attr, kind))

    print('\n== IRQ inputs (IO class 23) ==')
    for i in range(pairs[IRQ][0]):
        r = rec(IRQ, i)
        print('  irq[%d] -> %s  %s' % (i, gpio_name(r[0]), r))
    print('\n== LED outputs (IO class 24, field0 = GPIO-table index) ==')
    for i in range(pairs[LED][0]):
        r = rec(LED, i)
        g = rec(GPIO, r[0])
        print('  led[%d] -> gpio[%d] = %s  %s' % (i, r[0], gpio_name(g[0]) if g else '?', r))

    p = rec(POWER, 0)
    if p:
        on, off = p[0] & 0xff, p[0] >> 8
        rst, st = p[1] & 0xff, p[1] >> 8
        flags = p[2] | (p[3] << 16)
        print('\n== Power control (IO class 18) ==')
        for lbl, idx in (('power on/off out', on), ('power off out', off),
                         ('reset out', rst), ('power-good in', st)):
            g = rec(GPIO, idx)
            print('  %-17s gpio[%d] = %s' % (lbl, idx, gpio_name(g[0]) if g else 'none'))
        mul = lambda b: 10 if b else 1
        print('  power-on pulse  %d ms' % (((flags >> 24) & 0x7f) * mul(flags >> 31) * 10))
        print('  force-off hold  %d ms' % (((flags >> 16) & 0x7f) * mul((flags >> 23) & 1) * 10))
        print('  reset pulse     %d ms' % (((flags >> 8) & 0x7f) * mul((flags >> 15) & 1) * 10))

    k = rec(KCS, 0)
    if k:
        print('\n== KCS (IO class 2): LPC I/O 0x%x ==' % k[2])

    print('\n== Logical IO ids (IX_fl.bin) ==')
    cnt = struct.unpack('<H', ix[2:4])[0]
    ixe = [struct.unpack('<HH', ix[4 + 4 * i:8 + 4 * i]) for i in range(cnt)]
    for i, (c, idx) in enumerate(ixe):
        if c == 0xffff:
            continue
        r = rec(c - 1, idx) if 0 < c <= 39 else None
        pin = ''
        if c - 1 == GPIO and r:
            pin = gpio_name(r[0])
        elif c - 1 == IRQ and r:
            pin = gpio_name(r[0])
        elif c - 1 == LED and r:
            g = rec(GPIO, r[0]); pin = gpio_name(g[0]) if g else ''
        print('  0x%04x class=%2d idx=%3d %s' % (0x8000 | i, c, idx, pin))

    print('\n== Sensors with on-chip / I2C sources (IS_fl.bin) ==')
    for o in range(4, len(isf) - 21, 22):
        r = isf[o:o + 22]
        w = struct.unpack('<9H', r[4:22])
        api_i = w[7]
        nm = names[api_i] if api_i < len(names) else str(api_i)
        if 'ADC' in nm and 'ONCHIP' in nm:
            print('  sensor 0x%02x  ADC channel %d' % (r[0], w[3]))
        elif 'ONCHIP_FAN' in nm:
            print('  sensor 0x%02x  tach %d' % (r[0], w[3]))
        elif 'I2C' in nm or 'PMBUS' in nm.upper():
            busaddr = w[5]
            print('  sensor 0x%02x  i2c%d 0x%02x (7-bit) chan 0x%02x via %s' %
                  (r[0], busaddr >> 8, (busaddr & 0xff) >> 1, w[6] & 0xff, nm))

    if tmp:
        shutil.rmtree(tmp)


if __name__ == '__main__':
    main()
