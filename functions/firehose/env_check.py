"""Interactive environment check utility (NOT a unit test).

This module is intentionally NOT named test_*.py so it won't be imported by
`unittest discover` during CI.

Usage:
  python -m functions.firehose.env_check

Never print secrets in CI logs. This script prints only whether variables are
set and their lengths.
"""

from __future__ import annotations

import os

from dotenv import load_dotenv


def main() -> int:
    load_dotenv()

    api_key = os.environ.get("ONESIGNAL_REST_API_KEY")
    app_id = os.environ.get("ONESIGNAL_APP_ID")

    if api_key:
        print(f"ONESIGNAL_REST_API_KEY is set (length: {len(api_key)})")
    else:
        print("ONESIGNAL_REST_API_KEY is NOT set")

    if app_id:
        print(f"ONESIGNAL_APP_ID is set (length: {len(app_id)})")
    else:
        print("ONESIGNAL_APP_ID is NOT set")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
