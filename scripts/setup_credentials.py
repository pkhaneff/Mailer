"""
Credential setup script for Outlook PDF Watcher.
Stores IMAP passwords securely in Windows Credential Manager via keyring.
"""

import getpass
import sys

SERVICE_NAME = "outlook_pdf_watcher"


def store_credentials() -> None:
    """Prompt user for username and password, then store in Credential Manager."""
    try:
        import keyring
    except ImportError:
        print("[ERROR] 'keyring' package is required. Run 'pip install keyring'.", file=sys.stderr)
        sys.exit(1)

    print("=== Outlook PDF Watcher - Credential Setup ===")
    print("This utility securely stores your IMAP password in Windows Credential Manager.")
    print("Password will NOT be stored in any plain-text file.\n")

    username = input("Enter email username (e.g. user@company.com): ").strip()
    if not username:
        print("[ERROR] Username cannot be empty.", file=sys.stderr)
        sys.exit(1)

    password = getpass.getpass("Enter IMAP password (input is hidden): ")
    if not password:
        print("[ERROR] Password cannot be empty.", file=sys.stderr)
        sys.exit(1)

    password_confirm = getpass.getpass("Confirm password: ")
    if password != password_confirm:
        print("[ERROR] Passwords do not match.", file=sys.stderr)
        sys.exit(1)

    try:
        keyring.set_password(SERVICE_NAME, username, password)
        print(f"\n[SUCCESS] Password for '{username}' was securely stored in Windows Credential Manager!")
        print(f"Service: {SERVICE_NAME}")
    except Exception as exc:
        print(f"\n[ERROR] Failed to save password: {exc}", file=sys.stderr)
        sys.exit(1)


def verify_credentials() -> None:
    """Verify if a stored password exists for a given username."""
    try:
        import keyring
    except ImportError:
        print("[ERROR] 'keyring' package is required.", file=sys.stderr)
        sys.exit(1)

    username = input("Enter email username to check: ").strip()
    pwd = keyring.get_password(SERVICE_NAME, username)
    if pwd:
        print(f"[OK] A password is saved for '{username}' (length: {len(pwd)} characters).")
    else:
        print(f"[NOT FOUND] No password currently stored for '{username}'.")


def delete_credentials() -> None:
    """Remove stored password from Credential Manager."""
    try:
        import keyring
    except ImportError:
        print("[ERROR] 'keyring' package is required.", file=sys.stderr)
        sys.exit(1)

    username = input("Enter email username to delete password for: ").strip()
    try:
        keyring.delete_password(SERVICE_NAME, username)
        print(f"[SUCCESS] Deleted password for '{username}'.")
    except Exception as exc:
        print(f"[ERROR] Failed to delete: {exc}")


def main() -> None:
    """Menu dispatcher."""
    print("Outlook PDF Watcher - Credential Manager Tool")
    print("1. Store new password")
    print("2. Verify saved password exists")
    print("3. Delete saved password")
    print("4. Exit")

    choice = input("\nSelect an option (1-4): ").strip()
    if choice == "1":
        store_credentials()
    elif choice == "2":
        verify_credentials()
    elif choice == "3":
        delete_credentials()
    elif choice == "4":
        print("Exiting.")
    else:
        print("Invalid option.")


if __name__ == "__main__":
    main()
