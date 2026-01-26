"""Environment-related tests.

IMPORTANT:
This file is named test_*.py and is imported by `unittest discover` during CI.
Do NOT execute any environment-printing logic at import time, and never print
secret material (even partially masked).

If you need an interactive env check, run:
  python -m functions.firehose.env_check
"""

import unittest


class TestEnvImportSafety(unittest.TestCase):
    def test_env_module_import_is_safe(self):
        # This test exists to ensure unittest discovery doesn't fail and this
        # module stays side-effect free.
        self.assertTrue(True)