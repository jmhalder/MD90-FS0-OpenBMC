FILESEXTRAPATHS:prepend := "${THISDIR}/${PN}:"

SRC_URI:append:md90-fs0 = " \
    file://post-complete.override.yml \
    file://sol.override.yml \
    "
