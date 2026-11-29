FILESEXTRAPATHS:prepend := "${THISDIR}/${PN}:"

SRC_URI:append:md90-fs0 = " \
    file://aspeed-bmc-gigabyte-md90-fs0.dts \
    file://md90-fs0.cfg \
    "

# The board DTS is not upstream yet: drop it into the kernel tree so that
# "make aspeed/aspeed-bmc-gigabyte-md90-fs0.dtb" (KERNEL_DEVICETREE) finds it.
do_patch:append:md90-fs0() {
    install -m 0644 ${UNPACKDIR}/aspeed-bmc-gigabyte-md90-fs0.dts \
        ${S}/arch/arm/boot/dts/aspeed/
}
