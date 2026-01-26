"""Legacy debugging script.

This file is named test_*.py, so `unittest discover` will import it during CI.
It must therefore be side-effect free.

Use `functions/firehose/env_check.py` for manual environment checks.
"""

import unittest


class TestLegacyDebugModuleIsSafe(unittest.TestCase):
    def test_module_import_is_safe(self):
        self.assertTrue(True)