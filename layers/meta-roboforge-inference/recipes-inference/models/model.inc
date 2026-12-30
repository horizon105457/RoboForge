# SPDX-License-Identifier: GPL-3.0-or-later
# Private, operator-supplied input. Never fetch weights or install other files
# from the directory. BitBake tracks each input through its local fetcher.
LICENSE = "CLOSED"
COMPATIBLE_MACHINE = "^rk3588$"
inherit dpkg-raw
OVERRIDES:append = ":pn-${PN}"
RF_INPUT_BUNDLE ?= ""
DPKG_ARCH = "${DISTRO_ARCH}"
MAINTAINER = "RoboForge Build <build@roboforge.invalid>"
SRC_URI = "file://${RF_INPUT_BUNDLE}/manifest.json;unpack=0 \
           file://${RF_INPUT_BUNDLE}/${MODEL_FILE};unpack=0 \
           file://${RF_INPUT_BUNDLE}/NOTICE;unpack=0"
python () {
    import hashlib, json
    from pathlib import Path
    directory = d.getVar("RF_INPUT_BUNDLE")
    if not directory:
        raise bb.parse.SkipRecipe("No private bundle selected")
    manifest = Path(directory) / "manifest.json"
    bb.parse.mark_dependency(d, str(manifest))
    raw = manifest.read_bytes()
    meta = json.loads(raw)
    rev = meta.get("revision")
    if type(rev) is not int or rev < 1:
        bb.fatal("Set a positive integer revision in the model manifest")
    target = d.getVar("RF_MODEL_PLATFORM")
    if not target or meta.get("platform") != target or meta.get("runtime") != d.getVar("MODEL_RUNTIME"):
        bb.fatal("Incompatible platform or runtime in %s" % manifest)
    cores = meta.get("npu_cores")
    limit = 1 if d.getVar("MODEL_KIND") == "yolo" else int(d.getVar("RF_NPU_CORES") or 0)
    if type(cores) is not int or not 1 <= cores <= limit:
        bb.fatal("Incompatible NPU core count in %s" % manifest)
    digest = hashlib.sha256(raw).hexdigest()
    d.setVar("MODEL_MANIFEST_SHA256", digest)
    d.setVar("CHANGELOG_V", "%s+r%d.%s" % (d.getVar("PV"), rev, digest[:12]))
}

do_install() {
    dest="${D}/usr/share/roboforge/models/${MODEL_KIND}"
    install -d "$dest"
    install -m 0644 "${RF_INPUT_BUNDLE}/manifest.json" "${RF_INPUT_BUNDLE}/${MODEL_FILE}" "$dest/"
    install -Dm644 "${RF_INPUT_BUNDLE}/NOTICE" "${D}/usr/share/doc/${PN}/copyright"
}

python verify_installed_model() {
    import hashlib, json
    from pathlib import Path
    dest = Path(d.getVar("D")) / "usr/share/roboforge/models" / d.getVar("MODEL_KIND")
    raw = (dest / "manifest.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != d.getVar("MODEL_MANIFEST_SHA256"):
        bb.fatal("Model manifest changed during build")
    model = dest / d.getVar("MODEL_FILE")
    artifacts = json.loads(raw)["artifacts"]
    if set(artifacts) != {model.name} or not model.stat().st_size or model.stat().st_size != artifacts[model.name]["bytes"]:
        bb.fatal("Wrong model file or size in manifest")
    digest = hashlib.sha256()
    with model.open("rb") as f:
        for chunk in iter(lambda: f.read(1048576), b""):
            digest.update(chunk)
    if digest.hexdigest() != artifacts[model.name]["sha256"]:
        bb.fatal("Model SHA256 mismatch")
}
do_install[postfuncs] += "verify_installed_model"
