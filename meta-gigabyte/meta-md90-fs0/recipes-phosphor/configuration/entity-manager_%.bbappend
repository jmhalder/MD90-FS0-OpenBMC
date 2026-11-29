FILESEXTRAPATHS:prepend := "${THISDIR}/${PN}:"

SRC_URI:append:md90-fs0 = " file://md90-fs0.json"

# No IPMI FRU EEPROM on this board (the vendor kept FRU data in flash), so
# skip fru-device and its I2C bus scanning (VR / PMBus buses live here).
PACKAGECONFIG:remove:md90-fs0 = "ipmi-fru"

do_install:append:md90-fs0() {
    install -d ${D}${datadir}/${BPN}/configurations
    install -m 0444 ${UNPACKDIR}/md90-fs0.json ${D}${datadir}/${BPN}/configurations/
}
