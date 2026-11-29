FILESEXTRAPATHS:prepend := "${THISDIR}/${PN}:"

# Only the Intel ME channel exists on this board (SMLink0 on i2c2)
SRC_URI:append:md90-fs0 = " file://ipmb-channels.json"

do_install:append:md90-fs0() {
    install -d ${D}${datadir}/ipmbbridge
    install -m 0644 ${UNPACKDIR}/ipmb-channels.json ${D}${datadir}/ipmbbridge/
}
