# Keep only the daemons this board has hardware/config for
PACKAGECONFIG:remove:md90-fs0 = " \
    exitairtempsensor \
    external \
    intrusionsensor \
    mcutempsensor \
    psusensor \
    "
