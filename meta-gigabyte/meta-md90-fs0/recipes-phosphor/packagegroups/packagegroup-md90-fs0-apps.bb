SUMMARY = "OpenBMC for Gigabyte MD90-FS0 - Applications"
PR = "r1"

inherit packagegroup

# Pulls in machine-specific packages (md90-fs0-tools)
PACKAGE_ARCH = "${MACHINE_ARCH}"

PROVIDES = "${PACKAGES}"
PACKAGES = " \
        ${PN}-chassis \
        ${PN}-flash \
        ${PN}-system \
        "

PROVIDES += "virtual/obmc-chassis-mgmt"
PROVIDES += "virtual/obmc-flash-mgmt"
PROVIDES += "virtual/obmc-system-mgmt"

RPROVIDES:${PN}-chassis += "virtual-obmc-chassis-mgmt"
RPROVIDES:${PN}-flash += "virtual-obmc-flash-mgmt"
RPROVIDES:${PN}-system += "virtual-obmc-system-mgmt"

SUMMARY:${PN}-chassis = "MD90-FS0 chassis / power control"
RDEPENDS:${PN}-chassis = " \
        x86-power-control \
        "

SUMMARY:${PN}-flash = "MD90-FS0 BMC firmware update"
RDEPENDS:${PN}-flash = " \
        phosphor-software-manager \
        "

SUMMARY:${PN}-system = "MD90-FS0 system management"
RDEPENDS:${PN}-system = " \
        entity-manager \
        dbus-sensors \
        phosphor-pid-control \
        phosphor-host-postd \
        phosphor-post-code-manager \
        phosphor-sel-logger \
        phosphor-ipmi-ipmb \
        ipmitool \
        md90-fs0-tools \
        "
