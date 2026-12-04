"""Reject private files in Git history, the index, or release archives."""

import argparse
from pathlib import Path, PurePosixPath
import subprocess
import tarfile
import zipfile

PUBLIC_DOCUMENTS = {"README.md", "requirements.txt", "LICENSE"}
PRIVATE_EXTENSIONS = {".md", ".txt", ".doc", ".docx", ".odt", ".rtf", ".csv", ".xlsx", ".pptx", ".pdf", ".db", ".sqlite", ".sqlite3", ".pem", ".key", ".p12", ".pfx", ".log"}
PRIVATE_ROOTS = {"mailer", "data", "logs", "CustomerPDF", "pdf_storage", ".venv", "venv", "dist", "build"}


def private_path(name: str, archive: bool = False) -> bool:
    """Apply a deny-by-default document policy to a repository-relative path."""
    path = PurePosixPath(name.replace("\\", "/"))
    parts = path.parts
    if not parts or path.is_absolute() or ".." in parts:
        return True
    if archive and any(p.endswith((".egg-info", ".dist-info")) for p in parts):
        return False
    if name in PUBLIC_DOCUMENTS:
        return False
    if parts[0] in PRIVATE_ROOTS or parts[0].startswith("mailer."):
        return True
    if parts[0] == "docs":
        return not (len(parts) == 3 and parts[1] == "images" and path.suffix.lower() in {".png", ".svg", ".webp"})
    if path.name == "config.yaml" or path.name.startswith((".env", "client_secret", "token")):
        return True
    if "credentials" in path.name.lower() and path.suffix == ".json":
        return True
    return path.suffix.lower() in PRIVATE_EXTENSIONS or path.name.endswith((".db-wal", ".db-shm", ".db-journal"))


def git_names(history: bool) -> list[str]:
    if not history:
        raw = subprocess.check_output(["git", "ls-files", "-z"])
        return raw.decode().split("\0")
    raw = subprocess.check_output(["git", "log", "--all", "--format=", "--name-only", "-z"])
    return [n.lstrip("\n") for n in raw.decode().split("\0")]


def archive_names(path: Path) -> list[str]:
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as archive:
            return [n for n in archive.namelist() if not n.endswith("/")]
    with tarfile.open(path) as archive:
        names = [m.name for m in archive.getmembers() if m.isfile()]
    # Source distributions have a single project/version root directory.
    return [name.split("/", 1)[1] if "/" in name else name for name in names]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--history", action="store_true")
    parser.add_argument("--dist", type=Path)
    args = parser.parse_args()
    violations = []
    if args.dist:
        archives = sorted(p for p in args.dist.iterdir() if p.name.endswith((".whl", ".tar.gz", ".zip")))
        if not archives:
            parser.error("No release archives found")
        for archive in archives:
            violations += [f"{archive.name}: {name}" for name in archive_names(archive) if private_path(name, archive=True)]
    else:
        violations = sorted({n for n in git_names(args.history) if n and private_path(n)})
    if violations:
        # Report paths only; never print file contents or credential values.
        raise SystemExit("Private files are not permitted:\n" + "\n".join(violations))
    print("Public file policy: passed")


if __name__ == "__main__":
    main()
