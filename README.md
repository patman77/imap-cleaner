# imap-cleaner

A lightweight, interactive Python CLI for managing IMAP mailboxes. Browse your folder tree with size and unread counts, preview recent emails, and run rule-based cleanup — all from the terminal. No heavy dependencies beyond the Python standard library.

## Supported providers

| Provider | Host |
|---|---|
| Gmail (Google) | `imap.gmail.com` |
| IONOS (1&1) | `imap.ionos.de` |
| Arcor / Vodafone | `imap.arcor.de` |
| Yahoo Mail | `imap.mail.yahoo.com` |
| Outlook / Hotmail / Live | `imap-mail.outlook.com` |
| GMX | `imap.gmx.net` |
| Web.de | `imap.web.de` |
| T-Online | `secureimap.t-online.de` |
| Custom / Other | enter host manually |

All connections use IMAP over SSL on port 993.

### Gmail & Yahoo — App Passwords

Gmail and Yahoo require an **App Password** instead of your regular account password when 2-Step Verification is enabled:

- **Gmail:** Google Account → Security → 2-Step Verification → App passwords
- **Yahoo:** Yahoo Account Security → Generate app password

## Usage

```
python3 imap-cleaner.py
```

At startup you pick your mail provider, enter your email address and password (held in memory only, never written to disk), and land at the main menu:

```
── Main Menu ─────────────────────────────────────
  1  Show folders & statistics
  2  Preview emails in folder
  3  Run cleanup
  4  Create new folder
  0  Quit
```

### 1 — Folder overview

Displays all mailboxes as a tree with per-folder email count, unread count, and total size. You choose the depth to expand; deeper levels are rolled up with a `[+N]` child hint. A grand-total line and an optional flat breakdown sorted by size are shown at the end.

### 2 — Email preview

Shows the most recent N emails in any folder (date, sender, subject) without marking them as read (`BODY.PEEK`).

### 3 — Cleanup

Rule-based bulk cleanup with a mandatory dry-run preview before any changes are made:

- **Age filter** — match emails older than X days
- **Sender/domain block list** — match by substring (e.g. `@newsletter.de`, `noreply@spam.com`)
- **Staging folder** — matched emails are copied to a review folder first (defaults to the provider's Trash folder) instead of being permanently deleted; leave blank to delete directly

### 4 — Create folder

Creates a new IMAP folder if it does not already exist.

## Auto-reconnect

If the server drops the connection mid-session (common after idle timeouts), the tool reconnects transparently and prompts you to retry the last action.

## Requirements

Python 3.7+ — no third-party packages required.
