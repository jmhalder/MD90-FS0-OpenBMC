# MD90-FS0 BMC hardware map

Gigabyte doesn't publish a BMC schematic for the MD90-FS0, so every assignment
below was recovered from the vendor **Avocent MergePoint EMS 4.88** image
(`fw/488.bin`). That image stores its board wiring as data tables, not code:

| Vendor file (`/etc/default/ipmi/evb/`) | Contents |
|---|---|
| `IO_api.bin` | ordered list of driver vtables (IOAPI / IOSAPI names) |
| `IO_fl.bin`  | per-driver records: GPIO pins, IRQ pins, LEDs, power control, KCS, PWM |
| `IX_fl.bin`  | logical IO ids (0x80nn) → (driver class, record index) |
| `IS_fl.bin`  | sensor number → driver + bus/address/channel |

The `fullfw` IPMI daemon isn't stripped, so the logical ids could be tied to
named functions (`PowerButtonInit`, `Ctrl_IDLED_OnOff`, `mcddPowerInit`, …) by
disassembling it. `tools/decode-avocent-fw.py` re-does the table decoding and
`docs/vendor-io-tables.txt` is its output.

Confidence: **High** = two independent pieces of evidence agree (for example,
the vendor table and the AST2400 pin function). **Medium** = one clear source.
**Low** = inferred, so check it before you rely on it.

## SoC, memory, flash, console

| Item | Value | Confidence / evidence |
|---|---|---|
| SoC | AST2400 (ARM926EJ-S) | High |
| DRAM | 128 MiB @ 0x40000000; top 8 MiB is VGA | High: vendor `mem=120M` |
| BMC flash | 32 MiB SPI NOR, FMC CS0 | High: the image is 0x1738100 bytes, more than 16 MiB |
| Debug console | UART5 (OpenBMC `ttyS4`), 115200 8N1 | High: vendor u-boot uses 0x1e784000 |
| SPI1 | **Host BIOS flash**: don't enable | High: vendor `spi_flash.ko` with `BIOS_SEL_N` |

The vendor layout (u-boot @0, kernel @0x2c0000, squashfs @0x6c0000, plus
private-storage, MAC (mtd4) and SKU (mtd5) partitions) is replaced completely by
OpenBMC's static 32 MiB layout. **Back up the whole chip first** (see README).

## Power control (`mcddPowerInit` record, IO class 18)

| Signal | Pin | Dir | Confidence |
|---|---|---|---|
| Front-panel power button in | GPIOD0 | in, active-low | High: IRQ table, and D0 is the GPID0 pass-through input |
| Power button out (to PCH) | GPIOD1 | out, active-low | High: power record, and D1 is the GPID0 pass-through output |
| Front-panel reset button in | GPIOD2 | in, active-low | High: GPID2 pass-through input |
| Reset out | GPIOD3 | out, active-low | High: power record (reset id), GPID2 pass-through output |
| Power good (PS_PWROK) | **GPIOH0** | in, active-high | Medium: power record status id, no polarity flag. **Verify** |
| Power pulse / force-off / reset pulse | 500 ms / 6 s / 500 ms | – | High: decoded delay fields |

Verify PS_PWROK by running `md90-gpio-survey` with the host off and again with
it on. GPIOH0 should go from 0 to 1. If it doesn't, find the pin that does and
change `PS_PWROK` in the DTS `gpio-line-names`.

## Other GPIOs

| Function (vendor symbol) | Pin | Confidence |
|---|---|---|
| ID button (`OEMUsrModeIdISR_BF_ID_BTN`, back-door S3 task) | GPIOQ6 | High: IRQ table and discrete table agree |
| Host PLTRST# (`OEMUsrModeIdISR_CPU_RESET_IRQ`) | GPIOB4 | High: B4 is the LPCRST# ball |
| BMC reset button (`BMCResetButtonInit`) | GPIOB6 | Medium |
| PMBus alert (`OEMUsrModeIdISR_PMBUS_ALERT_IRQ`) | GPIOB3 | Medium |
| NMI out (`ChassisCtrlGenNMI`) | GPIOD5 | Medium; polarity **unknown**, so not driven |
| NMI button? | GPIOD4 | Low: it's the GPID4 pass-through input, unused |
| Heartbeat LED (`SystemInit`, LED blink) | GPIOG0 | Medium; polarity Low |
| Identify LED (`Ctrl_IDLED_OnOff`) | GPIOG1 | High: LED class and discrete class agree |
| Status LED (`OEMFaultLEDGreen`) | GPIOG2 | Medium |
| Fault LED (`OEMFaultLEDAmber`) | GPIOG3 | Medium |
| Chassis intrusion (`CASEOPEN` sensor) | GPIOQ7 | Medium |
| VBAT measurement enable (`mcddADCSensorRead`) | GPIOP4 | Medium |
| PMBus/ME arbitration (`PMBusAPILock`) | GPIOA0 in / GPIOA1 out | Medium: left alone |
| SCI to PCH (`OmscAPISetSCIEvent`) | GPIOC0 | Medium: left alone |
| `ChassisControlAction` | GPIOC1 | Medium: left alone |
| Thermal-trip clear | GPIOR2 | Medium: left alone |
| Management-LAN switch (`_SwitchMLAN_`) | GPIOR6 | Medium: left alone |
| **BIOS POST complete** | *(none)* | High: the vendor fw only uses port-80 snooping |

POST complete is required by x86-power-control. Here it's a D-Bus setting
(`/xyz/openbmc_project/control/host0/post_complete`, `md90-post-complete`)
rather than a GPIO, so the Redfish/IPMI "OS state" stays `Inactive` unless
something sets that flag.

## Host interfaces (LPC)

| Interface | Setting | Evidence |
|---|---|---|
| KCS (BIOS/OS in-band IPMI) | KCS3 @ I/O 0xCA2 | IO class 2 record `0x0ca2` |
| SOL | VUART @ 0x3F8, SIRQ 4 (COM1) | `aess_vuartdrv.ko` default parameters |
| POST codes | port 0x80 snoop | `G_sONCHIP_BIOSPOST_IOAPI` |

## KVM and virtual media

| Block | Setting | Evidence |
|---|---|---|
| Video engine | `&video`, captures the AST2400's own VGA (the host's onboard VGA) | vendor `aess_video.ko` |
| USB device | `&vhub`, USB port 1 (USB2D1 pins) for HID and mass-storage gadgets | vendor `g_ast_udc`, `g_kbdmouse`, `g_mass_storage` modules |
| Capture memory | 24 MiB reusable CMA pool (`jpegbuffer`) | sized for 1920x1200 x 4 bytes x 2 buffers + JPEG |

## Network

| MAC | Use | Evidence |
|---|---|---|
| MAC1 / `mac0` / eth0 | Shared NIC: NC-SI (RMII) to the Intel I350 | vendor `ncsi0`, MAC record entry 0 with flags `10 21` |
| MAC2 / `mac1` / eth1 | Dedicated port: RGMII PHY on MDIO2 | vendor `DEDICATED_NIC_IF=eth1`, entry 1 with flags `01 01` |

The vendor kept the MAC addresses in its own flash partition (mtd4), which
OpenBMC overwrites. `tools/find-vendor-macs.py` pulls them out of a full flash
backup. Then run `md90-set-mac <eth0> <eth1>` on OpenBMC.

RGMII clock delays (SCU48) are set by the bootloader. If the dedicated port
links but passes no traffic, compare SCU48 in `registers.txt` (captured by
`host-capture-vendor-state.sh`) with `devmem 0x1e6e2048` on OpenBMC.

## Sensors

### ADC (vendor `G_sONCHIP_ADC_IOSAPI`, scaling from `004.sdr`)

| Ch | Rail | Full scale | ScaleFactor |
|---|---|---|---|
| 0 | P12V | 14.79 V | 0.169 |
| 1 | P5V | 6.15 V | 0.4068 |
| 2 | P3V3 | 4.03 V | 0.6205 |
| 3 | P5V_STBY | 6.15 V | 0.4068 |
| 4 | P1V05_PCH | 2.50 V | 1.0 |
| 5 | P3V_BAT (gated by GPIOP4) | 7.40 V | 0.3381 |
| 6–7 | PVCCIN CPU0/1 | 2.50 V | 1.0 |
| 8–11 | PVDDQ AB/CD/EF/GH | 2.50 V | 1.0 |
| 12 | PVCCIO_PCH | 2.50 V | 1.0 |
| 13 | P1V5_PCH | 2.50 V | 1.0 |
| 14 | P1V05_STBY_PCH | 2.50 V | 1.0 |
| 15 | P1V0_AUX_LAN | 2.50 V | 1.0 |

The vendor table is shared across Gigabyte's Avocent boards, but all 16
channels have matching SDR records, so expect most of them to be populated.
A channel that reads 0 V on a running host isn't wired on this board. Delete
it from `md90-fs0.json`.

### Fans

Tach 0–6 = CPU0_FAN, CPU1_FAN, SYS_FAN1–5 (High). The vendor sets up PWM0–6
(Medium). The PWM-to-header pairing doesn't matter much because one PID zone
drives every PWM with the same duty. Lower-critical threshold 600 RPM (SDR).

### Temperatures

| Source | Bus / address | Notes |
|---|---|---|
| CPU die / DIMMs | PECI 0x30, 0x31 | The vendor read these through the ME. Direct PECI is enabled but **unverified**. |
| PCH (ME sensor 8) | i2c2, ME @ 0x2C (8-bit) via IPMB | Vendor param `0x022c` / `0xff08` |
| MB_TEMP1–3, SYS_TEMP | i2c4 0x4c, 0x4d, 0x4e, 0x4f | Chip type unknown; opt-in via `md90-enable-i2c-temps` |
| LAN_FP_TEMP, FP_TEMP | i2c5 0x4e, 0x4f | Same |
| CPU0/1 VR (IR3563B) | i2c10 / i2c11 0x70 | Not bound: the BMC never writes to VRs |
| PSU PMBus | i2c3 0x58 / 0x59 | Shared with the ME (A0/A1 arbitration); not bound |

### I2C buses

Vendor bus numbers are 0-based and match Linux `i2cN`. i2c9 (GPIOC0/C1) and
i2c13 (GPIOQ4/Q5) stay disabled because those pins show up in the vendor GPIO
table. i2c7 0x51 is the Gigabyte "DSC2.0" SKU EEPROM (read-only).
