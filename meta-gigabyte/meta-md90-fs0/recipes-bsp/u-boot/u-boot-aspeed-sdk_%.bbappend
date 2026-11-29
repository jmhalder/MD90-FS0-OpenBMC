FILESEXTRAPATHS:prepend := "${THISDIR}/files:"

# Adds arch/arm/dts/ast2400-gigabyte-md90fs0.dts (UBOOT_DEVICETREE).
# Generated against openbmc/u-boot 8e15f5c0 (the v2019.04 rev OpenBMC 2.18 pins).
SRC_URI:append:md90-fs0 = " file://0001-ARM-dts-aspeed-add-Gigabyte-MD90-FS0-BMC.patch"
