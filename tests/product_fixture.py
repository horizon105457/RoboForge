# SPDX-License-Identifier: GPL-3.0-or-later
"""Synthetic module inputs for offline configuration tests."""

import json

from scripts import modules, product


def offline_inputs(selected):
    pins = {}
    for name, spec in selected.items():
        if "deb" in spec:
            version = spec["deb"].get("version") or "1.0.0"
            member = dict(version=version, architecture="arm64" if spec.get("machine") else "all", sha256=spec["deb"].get("sha256", "0" * 64))
            pins[name] = {"deb": dict(github=spec["github"], **member)}
        else:
            src = spec["source"]
            pins[name] = {"source": dict(github=spec["github"], branch=src["branch"],
                                         commit=src.get("commit") or "1" * 40)}
    modules.validate(selected, pins)
    return pins


def fixture_modules(path):
    data = modules.requirements(path)
    selected = modules.select(data)
    board = product.read(product.ROOT / "config/boards" / (product.board_key(data["board"]) + ".yml"))
    return selected, offline_inputs(selected), modules.installation(selected, board)


def resolve(path):
    selected = modules.select(modules.requirements(path))
    return product.resolve(path, pins=offline_inputs(selected))


def release_version(name, deb):
    """Verify a trusted test package against its own receipt."""
    spec = modules.select(modules.requirements(product.ROOT / "config/products/full.yml"))[name]
    receipt = modules.DOWNLOADS / (deb.name + ".json")
    if not receipt.exists() and not receipt.is_symlink():
        receipt = deb.with_name(receipt.name)
    if receipt.is_symlink() or not receipt.is_file():
        raise ValueError(f"{name}: missing or unsafe release receipt: {receipt}")
    pin = json.loads(receipt.read_text())
    modules.validate({name: spec}, {name: {"deb": pin}})
    if pin["architecture"] != "all" or modules.filename(name, pin) != deb.name:
        raise ValueError(f"{name}: unexpected release filename or architecture")
    modules.verify(deb, name, pin)
    return pin["version"]
