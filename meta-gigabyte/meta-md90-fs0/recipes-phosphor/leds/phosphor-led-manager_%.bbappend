FILESEXTRAPATHS:prepend:md90-fs0 := "${THISDIR}/${PN}:"

SRC_URI:append:md90-fs0 = " file://led-group-config.json"

do_install:append:md90-fs0() {
    install -m 0644 ${UNPACKDIR}/led-group-config.json ${D}${datadir}/${PN}/
}
