# SPDX-License-Identifier: GPL-3.0-or-later
"""Exercise the bootstrap stderr filter without network access."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from scripts.product import ROOT


WRAPPER = ROOT / "layers/meta-roboforge-core/recipes-core/isar-mmdebstrap/files/rf-mmdebstrap.sh"


class BootstrapLog(unittest.TestCase):
    def test_delayed_items_preserve_archive_errors_and_exit_status(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake = Path(tmp) / "mmdebstrap"
            fake.write_text(r"""#!/bin/sh
printf '\000\377archive'
awk 'BEGIN {
    for (i = 0; i < 10000; i++)
        print "W: Tried to start delayed item mirror" i % 2 ", but failed"
}' >&2
echo "$1" >&2
echo "$1" >&2
exit "$2"
""")
            fake.chmod(0o755)
            for code in (0, 42):
                with self.subTest(code=code):
                    result = subprocess.run(
                        ["bash", WRAPPER, "E: real diagnostic", str(code)],
                        env=dict(os.environ, PATH=tmp + os.pathsep + os.environ["PATH"]),
                        capture_output=True, timeout=10)
                    self.assertEqual(result.returncode, code)
                    self.assertEqual(result.stdout, b"\x00\xffarchive")
                    self.assertEqual(result.stderr.splitlines(), [
                        b"W: Tried to start delayed item mirror0, but failed",
                        b"W: Tried to start delayed item mirror1, but failed",
                        b"E: real diagnostic", b"E: real diagnostic",
                        b"W: APT repeated 9998 delayed-item warnings above"])
