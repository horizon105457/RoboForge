# SPDX-License-Identifier: GPL-3.0-or-later
"""Public board identifiers. BSP paths and native machine names stay stable."""
import re

PUBLIC = {
    "orangepi-cm5-base": "RK3588s-opiCM5-base",
    "orangepi-cm5-minicore-v2": "RK3588s-opiCM5-minicoreV2",
    "yr7635-main-v20": "RK3576-yr7635",
}


def board_key(value):
    if not isinstance(value, str) or not re.fullmatch("[A-Za-z0-9][A-Za-z0-9-]*", value):
        raise ValueError("invalid board identifier")
    for key, label in PUBLIC.items():
        if value.lower() == label.lower():
            return key
    return value


def public_id(key):
    return PUBLIC.get(key, key)
