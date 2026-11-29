#!/usr/bin/env python3
"""Dump name/number/units/conversion/thresholds of full (type 1) SDRs from a
Gigabyte text-format .sdr file (e.g. fw/004.sdr)."""
import re, sys, json

def sx(v, bits):
    return v - (1 << bits) if v & (1 << (bits - 1)) else v

def main(path):
    t = open(path, encoding='utf-8-sig').read()
    out = {}
    for typ, ln, body in re.findall(r"_SDR_TYPE\s+(\w+)\s+_REC_LEN\s+(\w+)\s+(.*?)(?=_SDR_TYPE|\Z)", t, re.S):
        if int(typ, 16) != 1:
            continue
        b = [int(x, 16) for x in re.findall(r"^\s*([0-9A-Fa-f]{2})\s*$", body, re.M)]
        name = (re.findall(r"'([^']*)'", body) or [''])[0]
        M = sx(b[24] | ((b[25] & 0xc0) << 2), 10)
        B = sx(b[26] | ((b[27] & 0xc0) << 2), 10)
        R = sx(b[29] >> 4, 4); Be = sx(b[29] & 0xf, 4)
        conv = lambda x: round((M * x + B * 10 ** Be) * 10 ** R, 4)
        readable = b[18]          # bit0 LNC,1 LC,2 LNR,3 UNC,4 UC,5 UNR
        th = {}
        for bit, key, idx in ((0, 'LNC', 41), (1, 'LC', 40), (3, 'UNC', 38), (4, 'UC', 37)):
            if readable & (1 << bit):
                th[key] = conv(b[idx])
        out.setdefault(name, []).append({'num': b[7], 'units': b[21], 'M': M, 'B': B,
                                          'R': R, 'full_scale': conv(255), 'thresholds': th})
    json.dump(out, sys.stdout, indent=1)

if __name__ == '__main__':
    main(sys.argv[1])
