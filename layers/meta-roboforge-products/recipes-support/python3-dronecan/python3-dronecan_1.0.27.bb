# SPDX-License-Identifier: GPL-3.0-or-later
DESCRIPTION = "Upstream pure Python DroneCAN runtime for SocketCAN"
HOMEPAGE = "https://pypi.org/project/dronecan/"
LICENSE = "MIT"
inherit dpkg-raw
MAINTAINER = "RoboForge Build <build@roboforge.invalid>"
ISAR_CROSS_COMPILE = "0"
DPKG_ARCH = "all"
PR = "r1"
CHANGELOG_V = "${PV}+rf${PR}"
DEBIAN_DEPENDS = "python3"
DRONECAN_WHEEL = "dronecan-${PV}-py3-none-any.whl"

SRC_URI = "https://files.pythonhosted.org/packages/48/9f/fc77f73e9adb04ed1178083fc7d78dffa8f2fb98490a335fa3dcfdeb4402/${DRONECAN_WHEEL};unpack=0"
SRC_URI[sha256sum] = "206f70e44b74b85653acf53851df0f373dd4fe7f63db96df8cbb1e564112afeb"

python do_install() {
    from pathlib import Path, PurePosixPath
    import zipfile

    root = Path(d.getVar('D'))
    site = root / 'usr/lib/python3/dist-packages'
    version = d.getVar('PV')
    metadata = f'dronecan-{version}.dist-info/'
    with zipfile.ZipFile(Path(d.getVar('WORKDIR')) / d.getVar('DRONECAN_WHEEL')) as wheel:
        if 'Tag: py3-none-any' not in wheel.read(metadata + 'WHEEL').decode().splitlines():
            bb.fatal('DroneCAN wheel is not architecture-independent')
        for entry in wheel.infolist():
            path = PurePosixPath(entry.filename)
            if not entry.filename.startswith(('dronecan/', metadata)) or entry.is_dir():
                continue
            if path.is_absolute() or '..' in path.parts:
                bb.fatal('Invalid DroneCAN wheel member path')
            dest = site / path
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(wheel.read(entry))
            dest.chmod(0o644)
        license_out = root / 'usr/share/doc/python3-dronecan/copyright'
        license_out.parent.mkdir(parents=True, exist_ok=True)
        license_out.write_bytes(wheel.read(metadata + 'licenses/LICENSE'))
}
