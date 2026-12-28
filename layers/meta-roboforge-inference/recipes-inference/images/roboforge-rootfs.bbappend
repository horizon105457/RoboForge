# SPDX-License-Identifier: GPL-3.0-or-later
# Site settings affect only the assembled rootfs. Both application packages
# retain the original Debian conffile and remain reusable across products.
python () {
    configured = []
    for app in ("rkrobot-yolo", "rkrobot-llm"):
        path = d.getVar("RF_INPUT_CONFIG:pn-" + app)
        if path:
            configured.append(app)
            d.appendVar("RF_SITE_FILES", " " + path)
            d.appendVar("RF_INFERENCE_CONFIGS", " " + app + "=" + path)
    # Show only names, without exposing the local paths or configuration.
    d.setVar("RF_INFERENCE_CONFIG_APPS", " ".join(configured))
    if configured:
        d.appendVar("ROOTFS_POSTPROCESS_COMMAND", " rf_inference_configs")
}

rf_inference_configs() {
    for entry in ${RF_INFERENCE_CONFIGS}; do
        name=${entry%%=*}
        path=${entry#*=}
        run_privileged install -m 0644 "$path" "${ROOTFSDIR}/etc/$name/config.yaml"
    done
}
