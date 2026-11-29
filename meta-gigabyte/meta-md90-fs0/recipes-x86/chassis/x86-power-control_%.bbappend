FILESEXTRAPATHS:prepend := "${THISDIR}/${PN}:"

SRC_URI:append:md90-fs0 = " file://power-config-host0.json"

do_install:append:md90-fs0() {
    install -d ${D}${datadir}/${BPN}
    install -m 0644 ${UNPACKDIR}/power-config-host0.json ${D}${datadir}/${BPN}/
}
