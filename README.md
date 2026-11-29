# meta-gigabyte / md90-fs0: OpenBMC 2.18 for the Gigabyte MD90-FS0

This is an OpenBMC 2.18.0 machine layer for the **Gigabyte MD90-FS0**, sold as the
**Penguin Computing Relion 1900g**. The board's BMC is an ASPEED AST2400 with
128 MiB of RAM and 32 MiB of SPI flash, and it normally runs Avocent MergePoint
EMS (4.88 is the 128 MiB build). The host is dual Xeon E5-2600 v3/v4 on a C612
chipset.

The board wiring was reverse-engineered from the vendor firmware. Read
[`docs/HARDWARE.md`](docs/HARDWARE.md) for the evidence and how confident
each item is. Items marked VERIFY there are inferred, not measured.

## What you get

| Feature | Implementation |
|---|---|
| Web UI, Redfish, IPMI-over-LAN (lanplus), SSH | bmcweb + webui-vue, phosphor-ipmi-net |
| Host power on/off/cycle/reset, front-panel buttons, power restore policy | x86-power-control (GPIOD0–D3, PS_PWROK on GPIOH0) |
| In-band IPMI for BIOS and OS | KCS3 @ 0xCA2 (phosphor-ipmi-kcs) |
| Serial-over-LAN / host console | VUART @ 0x3F8 / IRQ4 (COM1), obmc-console (`ssh -p 2200`) and `ipmitool sol` |
| BIOS POST codes | LPC snoop 0x80 → Redfish PostCodes |
| 16 voltage sensors, 7 fan tachs | dbus-sensors ADC / AspeedFan, thresholds from the vendor SDR |
| CPU and DIMM temperatures | PECI (IntelCPUSensor). VERIFY: the vendor read them through the ME |
| PCH temperature, ME access | IPMB to the Intel ME on i2c2 (ipmbbridged, IpmbSensor) |
| Fan control | phosphor-pid-control: one zone, CPU and PCH stepwise curves, 100 % fail-safe |
| LEDs | heartbeat, identify (ID button and IPMI `chassis identify`), status, fault |
| BMC code update | web UI / Redfish with the `.static.mtd.tar` image |
| KVM over IP | AST2400 video engine (V4L2) + obmc-ikvm. Keyboard and mouse are a USB HID gadget on USB port 1 |
| Virtual media | web UI → bmcweb → nbd-proxy (jsnbd) → `/dev/nbdN` → USB mass-storage gadget |

LDAP, telemetry and the debug collector are left out to fit the 128 MiB RAM
and 32 MiB flash. You can re-enable them in `md90-fs0.conf`.

**Redfish can't be removed** without losing the web UI. webui-vue is a browser
client of bmcweb's Redfish API, and KVM and virtual media also run through
bmcweb. IPMI-over-LAN is separate (phosphor-ipmi-net) and stays either way.

**Memory budget for KVM.** The device tree reserves a 24 MiB CMA pool for the
video engine's capture buffers, which is enough for 1920x1200. CMA is lent to
ordinary page-cache and user allocations while KVM is idle, so it isn't lost
RAM. Expect about 85 MiB free for userspace with the pool in use, and a low
KVM frame rate on the 384 MHz ARM9 (JPEG compression is done in hardware).

## Layout

```
meta-gigabyte/
├── conf/layer.conf
├── docs/HARDWARE.md              pin map + evidence
├── docs/vendor-io-tables.txt     decoded vendor IO tables (raw)
├── tools/                        run on a PC / the server's host OS, not on the BMC
│   ├── decode-avocent-fw.py      re-derive the pin map from a vendor image
│   ├── sdr-thresholds.py         decode the vendor 004.sdr
│   ├── gen-entity-manager.py     regenerate md90-fs0.json from 004.sdr
│   ├── host-capture-vendor-state.sh   back up the vendor BMC flash + registers
│   └── find-vendor-macs.py       pull the BMC MACs out of that backup
└── meta-md90-fs0/
    ├── conf/machine/md90-fs0.conf
    ├── recipes-kernel/linux/     board DTS + kernel config fragment
    ├── recipes-bsp/u-boot/       board DTS patch for u-boot v2019.04
    ├── recipes-x86/chassis/      x86-power-control GPIO config
    ├── recipes-phosphor/         entity-manager, sensors, IPMI, console, LEDs, settings
    └── recipes-gigabyte/md90-fs0-tools/   bring-up helpers installed on the BMC
```

## 1. Build

You need a Linux machine (Ubuntu 22.04 or 24.04, or WSL2 on Windows) with about
100 GB of free disk, 16 GB of RAM or more, and a few hours for the first build.

```bash
sudo apt install git build-essential chrpath cpio diffstat file gawk lz4 zstd \
     python3 python3-pip wget xz-utils locales
git clone -b 2.18.0 https://github.com/openbmc/openbmc
cd openbmc
cp -r /path/to/meta-gigabyte .
. setup md90-fs0          # bash, not sh
bitbake obmc-phosphor-image
```

Output goes to `build/md90-fs0/tmp/deploy/images/md90-fs0/`:

* `image-bmc`: the full 32 MiB flash image, used for the first install and for recovery
* `obmc-phosphor-image-md90-fs0.static.mtd.tar`: for later updates through the web UI

## 2. Back up the vendor firmware first

OpenBMC overwrites the **whole** flash, including the partitions where the
vendor firmware kept the board's MAC addresses, SKU data, FRU and settings.
None of that is in Gigabyte's `488.bin`. Take a full-chip backup before
anything else:

* **Write down both BMC MAC addresses.** They're on the board label or in the
  vendor web UI. From the host OS: `ipmitool lan print 1` and `ipmitool lan print 8`.
* Dump the chip from the host OS. Either use
  `tools/host-capture-vendor-state.sh <culvert>`, which also saves the SCU/GPIO
  registers for comparison, or run Gigabyte's own tool from
  `utility/fwud/linux/`: `sudo ./socflash_x64 of=md90-vendor-backup.bin`.
* Keep the backup somewhere safe. `tools/find-vendor-macs.py md90-vendor-backup.bin`
  reads the MACs back out of it.

## 3. Flash OpenBMC

The AST2400's host bridges let the server's own OS rewrite the BMC flash. That's
how Gigabyte's tools work, and it's also the recovery path. Using Gigabyte's
`socflash` from the firmware package (Linux, UEFI shell or DOS):

```bash
# Linux host, as root (add iomem=relaxed to the kernel command line if /dev/mem access is refused)
cd utility/fwud/linux
sudo ./socflash_x64 if=/path/to/image-bmc of=md90-vendor-backup.bin   # backs up, then writes
```

In the UEFI shell it's `socflash.efi if=image-bmc of=backup.bin`, from `utility/fwud/uefi/`.
Then pull AC power for 30 seconds so the BMC cold-boots.

Don't use `gigaflash` or `bmcfwu`. They expect a signed Avocent `.img`/`.bin`.

## 4. First boot

1. **Console (optional):** UART5 on the BMC debug header, 115200 8N1. U-Boot prints
   `ast#`, and Linux comes up as `ttyS4`.
2. **Network:** both ports use DHCP. eth0 is the shared NIC (NC-SI through the
   I350 LAN1 port) and eth1 is the dedicated management port. From the host OS
   you can also run `ipmitool lan print 1` over KCS.
3. Log in as `root` / `0penBmc`, then change the password.
4. **Set the MAC addresses.** Without this, U-Boot picks random ones and you'll
   get a new DHCP lease on every boot.
   ```
   md90-set-mac <eth0/shared MAC> <eth1/dedicated MAC>
   reboot
   ```

## 5. Bring-up checklist (please report results)

| Check | How | Expected |
|---|---|---|
| Power good pin | `md90-gpio-survey > off; obmcutil poweron; sleep 60; md90-gpio-survey > on; diff off on` | GPIOH0 goes 0 → 1 |
| Power control | `obmcutil poweron` / `poweroff`, the front-panel button, `ipmitool chassis power cycle` | host follows; `obmcutil state` is correct |
| In-band IPMI | on the host OS: `ipmitool mc info` | manufacturer 15370 (Gigabyte) |
| SOL | `ssh -p 2200 root@<bmc>` or `ipmitool -I lanplus ... sol activate`, with BIOS console redirection on COM1 | BIOS/OS console appears |
| Voltages / fans | web UI → Sensors | plausible values; remove dead ADC channels from `md90-fs0.json` |
| CPU temps | `Die CPU1/2` sensors with the host on | present (PECI works). If not, see HARDWARE.md |
| I2C temperatures | `md90-i2c-scan 4 5`, then `md90-enable-i2c-temps` | devices at 0x4c–0x4f |
| LEDs / ID button | press ID, `ipmitool chassis identify 15` | identify LED blinks |
| KVM | web UI → Operations → KVM, with the host at BIOS setup | console shows up; keyboard works in BIOS |
| Virtual media | web UI → Operations → Virtual media, mount an ISO, check the BIOS boot menu | USB CD/disk shows up on the host |

If a pin turns out to be wrong, edit
`meta-md90-fs0/recipes-kernel/linux/linux-aspeed/aspeed-bmc-gigabyte-md90-fs0.dts`
(the `gpio-line-names` and `leds` sections), rebuild, and update through the web UI.

## Recovery

* **OpenBMC boots but misbehaves:** update through the web UI, or reflash from
  the host with `socflash` as in step 3.
* **OpenBMC doesn't boot:** the host-side bridges are hardware and stay usable
  while the BMC firmware is dead. `socflash_x64 if=md90-vendor-backup.bin`
  restores the vendor firmware exactly. This layer deliberately doesn't load
  the `aspeed-p2a-ctrl` driver, which would close that path. If the host-side
  path fails too, use an SPI programmer (SOIC clip) on the BMC flash with AC
  removed.
* **Security note:** leaving the bridges open means the host OS can read and
  write BMC memory and flash (CVE-2019-6260). That's fine for a lab machine,
  less so for a shared one.

## Validation done on this port

* The kernel DTS builds with dtc and was checked against the kernel DT
  bindings. The only warnings left are ones upstream AST2400 boards also
  produce.
* The U-Boot board DT and `u-boot.bin` cross-build from the exact U-Boot
  revision 2.18 pins. The binary is 386 KB, against a 384 KiB (0x60000)
  partition. Palmetto is the same size.
* The kernel (openbmc dev-6.6, meta-aspeed's g4 defconfig plus `md90-fs0.cfg`)
  cross-builds, and it boots in QEMU's AST2400 model (`quanta-q71l-bmc`) with
  the board DTB. Every DT device binds to its driver with no deferred probes:
  KCS3 @ 0xCA2, the VUART, LPC snoop, PECI, ADC + iio-hwmon, pwm-tacho, GPIO,
  gpio-leds, the 12 I2C buses, ipmb-dev on i2c2, both MACs (NC-SI on eth0),
  the watchdogs, the 5 OpenBMC flash partitions, the video engine (with its
  24 MiB CMA pool) and the USB virtual hub. With the debug/tracing options
  trimmed, the zImage is 2.96 MB, which leaves about 1.3 MB of the kernel
  partition for the initramfs. QEMU does log an
  "Error applying setting" pinctrl message for MAC1's RGMII pins, but upstream
  Q71L's DTB logs the same one, so it comes from the emulator.
* A full BitBake parse plus `bitbake -g obmc-phosphor-image` on OpenBMC 2.18.0
  finished with 0 errors and 0 warnings, so every bbappend, provider and
  RDEPENDS resolves.
* The entity-manager JSON validates against entity-manager's own schemas.

What hasn't been done: a complete `bitbake obmc-phosphor-image` (hours of
build time), and anything on real hardware.
