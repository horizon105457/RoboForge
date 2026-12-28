# SPDX-License-Identifier: GPL-3.0-or-later
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
from scripts.product import packages


class ProductTests(unittest.TestCase):
    def test_concrete_packages(self):
        self.assertEqual(packages(["libusb-1.0-0", "python3", "g++"]), "libusb-1.0-0 python3 g++")

    def test_requests_are_deduplicated(self):
        self.assertEqual(packages(["udev", "dbus", "udev"]), "udev dbus")

    def test_requires_concrete_package_names(self):
        for entry in ("-o", "foo=1", "foo:arm64", "../foo.deb", "BAD", "foo;bar", "x"):
            with self.subTest(entry=entry), self.assertRaisesRegex(ValueError, "Debian package"):
                packages([entry])


class LauncherTests(unittest.TestCase):
    def test_rejects_unknown_actions_and_paths_before_docker(self):
        for argv in (["clean"], ["parse", "../other"], ["build", "unknown-product"],
                     ["plan", "base", "../other"], ["parse", "base", "other"],
                     ["build", "base", "--help"], ["test", "extra"]):
            with self.subTest(argv=argv):
                result = subprocess.run([str(ROOT / "build.sh"), *argv],
                                        env={"PATH": "/usr/bin:/bin"}, capture_output=True)
                self.assertEqual(result.returncode, 2, result.stderr)

    def test_no_implicit_build(self):
        output = subprocess.check_output([str(ROOT / "build.sh")], text=True)
        self.assertIn("Usage:", output)
