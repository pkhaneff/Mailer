<p align="center">
  <img src="docs/images/cover.svg" alt="MailLingerK — Extract PDF email attachments and organize them locally" width="100%">
</p>

<p align="center">
  <strong>Extract PDF attachments. Organize by customer. Store locally.</strong>
</p>

<p align="center">
  <a href="#getting-started">Getting started</a> ·
  <a href="#features">Features</a> ·
  <a href="#data-handling-and-mailbox-access">Data handling</a> ·
  <a href="https://github.com/pkhaneff/Mailer/releases">Releases</a> ·
  <a href="LICENSE">MIT License</a>
</p>

## From inbox to organized files

MailLingerK is a desktop application that monitors a mailbox, matches messages against configured sender addresses, and saves PDF attachments into customer and date directories. It is intended for recurring document workflows involving invoices, quotations, and similar email attachments.

The application connects directly to your mail server. Attachment files, processing records, and application logs are stored on your computer. No project-operated backend or separate database server is required.

> **Current status:** version `0.1.1` supports IMAP and POP3 with username/password authentication. Gmail API, Microsoft Graph, and OAuth 2.0 sign-in are not implemented. Account compatibility depends on the email provider's authentication requirements and your organization's access policies.

## Features

| Capability | Behavior |
| --- | --- |
| Sender-based routing | Map one or more sender addresses to each customer directory. |
| Date-based organization | Group attachments by the effective message date, converted to the configured time zone. |
| Processing-state tracking | Use SQLite records to identify previously processed messages and display processing statistics. |
| Filename collision handling | Use the recommended `suffix` policy to append `_2`, `_3`, and so on when a destination filename already exists. See the `skip` limitation below. |
| PDF header validation | Check for the `%PDF-` header and sanitize attachment filenames before saving. This does not validate the entire PDF or scan for malware. |
| Scheduled scanning | Run a single scan or poll at a configurable interval. IMAP also supports a date-based lookback window. |
| Desktop interface and CLI | Configure accounts and customers, view recent attachments and processing statistics, or run scans from the command line. |
| Windows notifications | Display notifications when attachments are saved or errors occur, with logging as a fallback. |

### Desktop interface

![Desktop dashboard showing synthetic customers and attachment records](docs/images/dashboard.png)

*Screenshot captured from the current source using synthetic data. The current interface is in Vietnamese. The Python package retains the original name, `outlook_pdf_watcher`.*

### Output directory structure

```text
CustomerPDF/
├── Customer_A/
│   └── 04122026/
│       ├── invoice.pdf
│       └── invoice_2.pdf
└── Customer_B/
    └── 04122026/
        └── quotation.pdf
```

This example uses the date format `%d%m%Y` and the `suffix` collision policy. For IMAP, the application prefers the server's `INTERNALDATE`; it falls back to the message's `Date` header, then the current time if neither is available. The effective timestamp is converted to the configured time zone before the date directory is created.

## Getting started

### 1. Create a Python environment

You need **Python 3.10 or later**, network access to your mail server, and write permission for the output directory. The desktop interface uses PyQt6; Python provides the SQLite interface.

```bash
git clone https://github.com/pkhaneff/Mailer.git
cd Mailer
```

**Windows — PowerShell**

```powershell
py -3 -m venv mailer
.\mailer\Scripts\Activate.ps1
```

**macOS / Linux**

```bash
python3 -m venv mailer
source mailer/bin/activate
```

Verify that `python --version` reports Python 3.10 or later, then install the dependencies and the project in editable mode:

```bash
python -m pip install -r requirements.txt
python -m pip install -e .
```

### 2. Configure the application

Copy [config.example.yaml](config.example.yaml) to `config.yaml`. The following command preserves an existing configuration:

```bash
python -c "from pathlib import Path; p = Path('config.yaml'); p.exists() or p.write_bytes(Path('config.example.yaml').read_bytes())"
```

Replace the example values with your own settings:

| Section | Settings |
| --- | --- |
| `email` | Protocol (`imap` or `pop3`), server hostname, port, `use_ssl`, and username. For implicit TLS, IMAP commonly uses port 993 and POP3 uses port 995. Set `use_ssl: true` for these connections. |
| `storage` | Output directory, date format, time zone, and filename collision policy. A relative path such as `./CustomerPDF` is supported. Use `conflict_policy: suffix`. |
| `database` | Path to the local SQLite database used for processing-state tracking. |
| `customers` | Customer identifiers, directory names, and sender addresses to match. |
| `monitor` | Polling interval, startup search mode, lookback period, and notification preferences. |

Keep passwords out of YAML files. Enter and save your password in the Mail configuration tab, or use the credential setup utility:

```bash
python scripts/setup_credentials.py
```

### 3. Launch the desktop application

```bash
python -m outlook_pdf_watcher ui
```

Configure your mail account and output directory, add customers, and save the configuration. Test the connection before starting mailbox monitoring.

**Platform support:** desktop notifications and file/directory opening actions are primarily implemented for Windows. The application can run from source on macOS/Linux, but desktop integration is limited. The CI workflow builds Windows executable archives; macOS/Linux currently use source installation. Executable builds are not code-signed.

### Command-line interface

Run these commands from the project directory with the virtual environment activated:

| Command | Purpose |
| --- | --- |
| `python -m outlook_pdf_watcher check-config` | Validate the configuration and check whether credentials are available. |
| `python -m outlook_pdf_watcher test-connection` | Test authentication and mailbox access. |
| `python -m outlook_pdf_watcher dry-run` | Inspect up to 10 unprocessed messages without saving attachments or recording message-processing results. May initialize the database and write application logs. |
| `python -m outlook_pdf_watcher scan-once` | Run one scan and exit. |
| `python -m outlook_pdf_watcher run` | Poll the mailbox continuously. Press `Ctrl+C` to stop. |

## Data handling and mailbox access

- **Local persistence:** PDF attachments are saved to your selected directory, processing records to SQLite, and application logs to `logs/` by default. The current processing workflow does not require a project-operated relay server.
- **Credential storage:** the application uses `keyring` with an available operating-system credential store, or the `MAILLINGERK_PASSWORD` environment variable. The legacy `OUTLOOK_PDF_WATCHER_PASSWORD` variable is also supported. Do not commit passwords, tokens, or personal configuration files.
- **IMAP access:** the mailbox is selected in read-only mode, and message content is fetched with `BODY.PEEK[]` to avoid setting the `\Seen` flag.
- **POP3 access:** the client retrieves messages without issuing deletion commands. Read/unread behavior depends on the server; POP3 does not provide IMAP-style message flags.
- **File writes:** attachments are written to a temporary file in the destination directory, flushed to disk, and moved into place with `os.replace`. This reduces partial-file exposure; it does not provide a transaction spanning both the filesystem and SQLite.
- **Backups:** back up both the attachment directory and the SQLite database if you need to recover files and processing history after a device failure.
- **Cloud-synced directories:** choosing an output directory inside OneDrive, iCloud Drive, or another synchronized folder may cause that service to upload files according to your settings.

### Known limitations

- **Authentication:** Gmail API, Microsoft Graph, and OAuth 2.0 are not implemented. A provider may require an app password, disable IMAP/POP3, or require administrator approval. The application does not override organizational access policies.
- **Collision policy:** `suffix` is the recommended policy for a single application instance. The `skip` option currently resolves to the existing destination path and can overwrite that file; it does not reliably skip existing files. Do not run multiple instances against the same output directory if collision avoidance is required.
- **POP3 searches:** POP3 does not support IMAP-style folders or server-side date searches. The current POP3 implementation returns all available message identifiers; the configured lookback window is not applied to POP3 retrieval.
- **Startup mode:** IMAP `backfill` applies a rolling date-based search window. The current `latest` mode searches all available messages and relies on processing records to exclude those already handled; it does not restrict a fresh database to newly arriving messages.
- **PDF checks:** header validation does not guarantee that a PDF is well-formed, safe, or free of malicious content.

## Roadmap

The following items are planned directions and are **not included in the current release**:

- Gmail API integration with OAuth 2.0 authorization.
- Microsoft Graph integration with delegated mailbox permissions.
- Browser-based sign-in, minimum necessary access scopes, and secure token storage.
- Multiple-account management and local email/PDF import.
- Improved macOS/Linux integration and application packaging.

## CI and release automation

GitHub Actions checks the public file policy and scans reachable Git history with Gitleaks before running the test suite on Windows, macOS, and Linux with Python 3.10 and 3.11. It then builds a wheel, a source distribution, and a Windows executable archive, and checks distribution contents for private files.

Version tags matching `v*` publish the built artifacts to GitHub Releases only after these jobs succeed. Windows archives include the executable, example configuration, README, and MIT License; a SHA-256 checksum is provided separately. Build artifacts never include personal configuration, local databases, or runtime logs.

## Development and testing

```bash
python -m pytest
```

Source code lives in `src/outlook_pdf_watcher/`. The test suite covers configuration validation, attachment filtering, file storage, persistence, scan coordination, and selected UI components. Tests use synthetic data and mocks; they do not establish compatibility with a live mail server.

When opening a [GitHub issue](https://github.com/pkhaneff/Mailer/issues), include your operating system, Python version, reproduction steps, and redacted logs. Do not attach real account configurations, credentials, tokens, or customer documents.

## License

Released under the [MIT License](LICENSE). The license covers the source code; use of email services remains subject to provider terms and organizational data policies.
