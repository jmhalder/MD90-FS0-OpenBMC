SUMMARY = "Gigabyte MD90-FS0 bring-up and verification helpers"
DESCRIPTION = "Scripts used to verify the board wiring recovered from the \
vendor firmware (GPIO survey, I2C scan), set the BMC MAC addresses, and \
optionally enable the unverified I2C temperature sensors."
LICENSE = "Apache-2.0"
LIC_FILES_CHKSUM = "file://${COREBASE}/meta/files/common-licenses/Apache-2.0;md5=89aea4e17d99a7cacdbeed46a0096b10"

SRC_URI = " \
    file://md90-gpio-survey \
    file://md90-i2c-scan \
    file://md90-set-mac \
    file://md90-post-complete \
    file://md90-enable-i2c-temps \
    file://md90-fs0-i2c-temps.json \
    "

S = "${UNPACKDIR}"

PACKAGE_ARCH = "${MACHINE_ARCH}"

RDEPENDS:${PN} = "bash i2c-tools libgpiod-tools u-boot-fw-utils"

do_install() {
    install -d ${D}${bindir}
    for f in md90-gpio-survey md90-i2c-scan md90-set-mac md90-post-complete \
             md90-enable-i2c-temps; do
        install -m 0755 ${S}/${f} ${D}${bindir}/
    done
    install -d ${D}${datadir}/${BPN}
    install -m 0644 ${S}/md90-fs0-i2c-temps.json ${D}${datadir}/${BPN}/
}

FILES:${PN} += "${datadir}/${BPN}"
