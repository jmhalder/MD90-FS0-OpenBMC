#!/bin/bash
# Run this ON THE SERVER'S HOST OS (Linux, as root) while the BMC is still
# running the vendor Avocent firmware.  It captures everything you need to
# (a) go back to the vendor firmware and (b) double-check the OpenBMC port.
#
# Needs culvert (https://github.com/amboar/culvert, build it on the host:
#   apt install build-essential meson flex bison swig device-tree-compiler libyaml-dev
#   git clone https://github.com/amboar/culvert && cd culvert
#   meson setup build && meson compile -C build)
# On kernels with CONFIG_STRICT_DEVMEM/IO_STRICT_DEVMEM you may need to boot
# the host with  iomem=relaxed  for the bridge to be reachable.
#
#   ./host-capture-vendor-state.sh /path/to/culvert  [outdir]
set -euo pipefail
CULVERT=${1:?path to culvert binary}
OUT=${2:-md90-fs0-vendor-$(date +%Y%m%d-%H%M%S)}
mkdir -p "$OUT"
cd "$OUT"

echo "== bridge probe" | tee probe.txt
"$CULVERT" probe 2>&1 | tee -a probe.txt || true

reg() { "$CULVERT" read --type=reg "$1" via "${VIA:-ilpc}" 2>/dev/null | tail -1; }

echo "== SCU (pinmux, straps, MAC delays) and GPIO registers"
{
  for off in $(seq 0 4 0x1a0); do
    a=$(printf '0x%08x' $((0x1e6e2000 + off)))
    echo "$a $(reg "$a")"
  done
  # GPIO data / direction for every bank
  for base in 0x1e780000 0x1e780020 0x1e780070 0x1e780078 0x1e780080 0x1e780088 0x1e7801e0; do
    echo "$base data $(reg "$base")  dir $(reg $(printf '0x%08x' $((base + 4))))"
  done
} | tee registers.txt

# culvert gates the BMC CPU while dumping and resets the SoC afterwards,
# so grab the live register state first.
echo "== full 32 MiB BMC flash dump (read-only, keeps MACs/SKU/FRU/SEL partitions)"
"$CULVERT" read --type=firmware > vendor-full-flash.bin
ls -l vendor-full-flash.bin
sha256sum vendor-full-flash.bin | tee vendor-full-flash.bin.sha256

echo "== host-visible IPMI state (optional, needs ipmitool + ipmi_si)"
if command -v ipmitool >/dev/null; then
  for c in "mc info" "lan print 1" "lan print 8" "fru print" "sdr elist full" "sel elist"; do
    echo "### ipmitool $c"; ipmitool $c 2>&1 || true
  done > ipmitool.txt
fi

echo
echo "Saved in $(pwd). Keep vendor-full-flash.bin somewhere safe: it is the only"
echo "way back to a byte-identical vendor BMC (MAC addresses, SKU, FRU, settings)."
