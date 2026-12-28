# SPDX-License-Identifier: GPL-3.0-or-later
DESCRIPTION = "RKNN Lite2 bindings for Noble ARM64 CPython 3.12"
require rknn.inc
DEPENDS = "rockchip-rknn-runtime"
DEBIAN_DEPENDS = "rockchip-rknn-runtime (= ${CHANGELOG_V}), python3 (>= 3.12), python3 (<< 3.13), python3-numpy, python3-psutil, python3-ruamel.yaml"
RKNN_WHEEL = "rknn_toolkit_lite2-${PV}-cp312-cp312-manylinux_2_17_aarch64.manylinux2014_aarch64.whl"
NPU_ASSET = "rknn-toolkit-lite2/packages/${RKNN_WHEEL}"
SRC_URI[asset.sha256sum] = "5cea0e6ff6e52974debf21719b4499803b5ab62550107274e709846531bf53e1"

python do_install() {
    import zipfile
    from pathlib import Path, PurePosixPath
    vendor = Path(d.getVar('WORKDIR')) / 'vendor'
    target = Path(d.getVar('D')) / 'usr/lib/python3/dist-packages'
    target.mkdir(parents=True)
    with zipfile.ZipFile(vendor / d.getVar('NPU_FILE')) as archive:
        metadata = 'rknn_toolkit_lite2-' + d.getVar('PV') + '.dist-info/'
        wheel = archive.read(metadata + 'WHEEL').decode()
        if 'Tag: cp312-cp312-manylinux_2_17_aarch64' not in wheel:
            bb.fatal('Unexpected official Lite2 Python/architecture tag')
        for member in archive.infolist():
            path = PurePosixPath(member.filename)
            if path.is_absolute() or '..' in path.parts or not member.filename.startswith(('rknnlite/', metadata)):
                bb.fatal('Unexpected Lite2 wheel member path')
            destination = target / member.filename
            if member.is_dir():
                destination.mkdir(parents=True, exist_ok=True)
            else:
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes(archive.read(member))
                destination.chmod(0o644)
    notice = Path(d.getVar('D')) / 'usr/share/doc/rockchip-rknn-lite2/copyright'
    notice.parent.mkdir(parents=True)
    notice.write_bytes((vendor / d.getVar('NPU_NOTICE')).read_bytes())
}

do_prepare_build:append() {
    cat >> ${S}/debian/rules <<'EOF'

override_dh_strip:
	:
override_dh_dwz:
	:
EOF
}
