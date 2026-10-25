"""Host-authorized local administrator password recovery."""

import argparse
import getpass
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from server.database_utils import password_policy_errors, reset_admin_password


def main():
    parser = argparse.ArgumentParser(
        description="Reset an existing local administrator password."
    )
    parser.add_argument("--username", required=True, help="Existing administrator username")
    args = parser.parse_args()

    password = getpass.getpass("New password: ")
    confirmation = getpass.getpass("Confirm new password: ")
    if password != confirmation:
        parser.error("Passwords do not match")

    errors = password_policy_errors(password)
    if errors:
        parser.error("; ".join(errors))

    if not reset_admin_password(args.username, password):
        parser.error("No matching administrator account")

    print("Administrator password reset. Restart the application to invalidate active sessions.")


if __name__ == "__main__":
    main()
