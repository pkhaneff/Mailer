"""Keep internal documents and local account data out of public releases."""
import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("public_tree", Path(__file__).resolve().parents[1] / "scripts/check_public_tree.py")
policy = importlib.util.module_from_spec(spec)
spec.loader.exec_module(policy)


def test_private_workspace_and_account_files_are_rejected():
    for name in ["docs/docs/ba/requirements.md", "docs/architecture.md", "notes.md", "handoff.txt", "config.yaml", ".env", "data/state.db", "mailer/pyvenv.cfg", "token.json", "client_secret.json", "private.key"]:
        assert policy.private_path(name), name


def test_public_product_files_are_allowed():
    for name in ["README.md", "LICENSE", "requirements.txt", "config.example.yaml", "docs/images/cover.svg", "docs/images/dashboard.png", ".github/workflows/ci.yml", "src/outlook_pdf_watcher/assets/logo.svg"]:
        assert not policy.private_path(name), name


def test_archive_paths_cannot_escape_the_distribution():
    for name in ["../config.yaml", "/tmp/notes.md", "src/../../private.key"]:
        assert policy.private_path(name, archive=True), name
