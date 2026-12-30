# SPDX-License-Identifier: GPL-3.0-or-later
"""Resolve complete examples as local recipes without touching site files."""
import re
import unittest
from unittest.mock import patch

import yaml

from product_fixture import resolve
from scripts import product


class Documentation(unittest.TestCase):
    def test_recipes_and_links(self):
        root = product.ROOT
        recipe = root / "config/recipes/local-example.yml"
        read = product.load_yaml
        count = 0
        for path in [root / "README.md", root / "CONTRIBUTING.md", *(root / "docs").glob("*.md")]:
            text = path.read_text()
            for link in re.findall(r"\]\(([^()\s#]+)(?:#[^)]*)?\)", text):
                if ":" not in link:
                    self.assertTrue((path.parent / link).exists(), f"{path.name}: {link}")
            for block in re.findall(r"^```yaml\n(.*?)^```", text, re.M | re.S):
                if not re.search("^extends:", block, re.M):
                    continue
                with self.subTest(document=path.name):
                    def source(p):
                        return yaml.load(block, Loader=product.UniqueLoader) if p == recipe.resolve() else read(p)
                    with patch.object(product, "load_yaml", side_effect=source):
                        resolve(recipe)
                    count += 1
        self.assertGreaterEqual(count, 10)
