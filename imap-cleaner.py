#!/usr/bin/env python3
"""
Interactive IMAP Explorer & Cleanup
Run locally — password is never stored, only held in memory during the session.
"""

import imaplib
import email
import os
import re
import sys
import getpass
from datetime import datetime, timedelta
from email.utils import parsedate_to_datetime

# Parses IMAP LIST lines: (\Flags) "sep" name  —  handles both quoted and
# unquoted folder names (e.g. IONOS returns INBOX unquoted).
_LIST_RE = re.compile(
    r'\([^)]*\)'                      # (\Flags...)
    r'\s+(?:"[^"]*"|NIL)\s+'         # separator: "." or NIL
    r'(?P<name>"[^"]*"|[^\s\r\n]+)'  # name: quoted or bare token
)

# ── Provider profiles ─────────────────────────────────────────────────────────

PROVIDERS = {
    "gmail": {
        "label":    "Gmail (Google)",
        "host":     "imap.gmail.com",
        "port":     993,
        "auth":     "app_password",
        "auth_note": (
            "Gmail requires an App Password when 2-Step Verification is on.\n"
            "  Generate one at: Google Account → Security → App passwords"
        ),
        "folder_map": {
            "TRASH": "[Gmail]/Trash",
            "SENT":  "[Gmail]/Sent Mail",
            "SPAM":  "[Gmail]/Spam",
            "ALL":   "[Gmail]/All Mail",
        },
    },
    "ionos": {
        "label":    "IONOS (1&1)",
        "host":     "imap.ionos.de",
        "port":     993,
        "auth":     "password",
        "auth_note": None,
        "folder_map": {"TRASH": "Trash", "SENT": "Sent", "SPAM": "Spam"},
    },
    "arcor": {
        "label":    "Arcor / Vodafone",
        "host":     "imap.arcor.de",
        "port":     993,
        "auth":     "password",
        "auth_note": None,
        "folder_map": {"TRASH": "Trash", "SENT": "Sent", "SPAM": "Spam"},
    },
    "yahoo": {
        "label":    "Yahoo Mail",
        "host":     "imap.mail.yahoo.com",
        "port":     993,
        "auth":     "app_password",
        "auth_note": (
            "Yahoo requires an App Password.\n"
            "  Generate one at: Yahoo Account Security → Generate app password"
        ),
        "folder_map": {"TRASH": "Trash", "SENT": "Sent", "SPAM": "Bulk Mail"},
    },
    "outlook": {
        "label":    "Outlook / Hotmail / Live",
        "host":     "imap-mail.outlook.com",
        "port":     993,
        "auth":     "password",
        "auth_note": None,
        "folder_map": {"TRASH": "Deleted", "SENT": "Sent", "SPAM": "Junk"},
    },
    "gmx": {
        "label":    "GMX",
        "host":     "imap.gmx.net",
        "port":     993,
        "auth":     "password",
        "auth_note": None,
        "folder_map": {"TRASH": "Trash", "SENT": "Sent", "SPAM": "Spam"},
    },
    "webde": {
        "label":    "Web.de",
        "host":     "imap.web.de",
        "port":     993,
        "auth":     "password",
        "auth_note": None,
        "folder_map": {"TRASH": "Trash", "SENT": "Sent", "SPAM": "Spam"},
    },
    "tonline": {
        "label":    "T-Online",
        "host":     "secureimap.t-online.de",
        "port":     993,
        "auth":     "password",
        "auth_note": None,
        "folder_map": {"TRASH": "Trash", "SENT": "Sent", "SPAM": "Spam"},
    },
    "custom": {
        "label":    "Custom / Other",
        "host":     None,
        "port":     993,
        "auth":     "password",
        "auth_note": None,
        "folder_map": {},
    },
}

def select_provider():
    print("\n── Select Mail Provider ──────────────────────────")
    keys = list(PROVIDERS.keys())
    for i, key in enumerate(keys, 1):
        p = PROVIDERS[key]
        host_str = p["host"] or "enter manually"
        print(f"  {i:<3} {p['label']:<28} {host_str}")
    print()
    while True:
        choice = input("Provider [1]: ").strip()
        if not choice:
            return dict(PROVIDERS[keys[0]])
        if choice.isdigit() and 1 <= int(choice) <= len(keys):
            return dict(PROVIDERS[keys[int(choice) - 1]])
        print(f"  Enter a number between 1 and {len(keys)}.")

# ── Connection ────────────────────────────────────────────────────────────────

def connect():
    provider = select_provider()

    host = provider["host"]
    if host is None:
        host = input("IMAP host (e.g. imap.example.com): ").strip()
        if not host:
            print("No host entered.")
            sys.exit(1)
        port_input = input(f"Port [{provider['port']}]: ").strip()
        provider["host"] = host
        provider["port"] = int(port_input) if port_input.isdigit() else provider["port"]

    if provider["auth_note"]:
        print(f"\n  Note: {provider['auth_note']}")

    user = input("Email address: ").strip()
    if not user:
        print("No email address entered.")
        sys.exit(1)
    password = getpass.getpass("Password (not stored longer than necessary): ")
    print(f"\nConnecting to {provider['host']}:{provider['port']} ...")
    try:
        mail = imaplib.IMAP4_SSL(provider["host"], provider["port"])
        mail.login(user, password)
        print(f"✓ Logged in as {user}\n")
        return mail, user, password, provider
    except imaplib.IMAP4.error as e:
        print(f"✗ Login failed: {e}")
        sys.exit(1)

# ── Folder helpers ────────────────────────────────────────────────────────────

def list_folders(mail):
    folders = []
    for args in [('""', "*"), ()]:
        try:
            status, data = mail.list(*args)
            if status == "OK" and data:
                break
        except Exception:
            continue
    else:
        return folders

    for item in data:
        if not item:
            continue
        if isinstance(item, tuple):
            item = item[0]
        decoded = item.decode(errors="replace")
        m = _LIST_RE.search(decoded)
        if not m:
            continue
        name = m.group("name").strip()
        if name.startswith('"') and name.endswith('"'):
            name = name[1:-1]
        if name and name.upper() != "NIL":
            folders.append(name)
    return folders

def human_size(size_bytes):
    """Convert bytes to human-readable string."""
    for unit in ("B", "KB", "MB", "GB"):
        if size_bytes < 1024:
            return f"{size_bytes:.1f} {unit}"
        size_bytes /= 1024
    return f"{size_bytes:.1f} TB"

# Cache so each folder is only queried once per session
_stats_cache = {}

def folder_stats(mail, folder):
    if folder in _stats_cache:
        return _stats_cache[folder]
    try:
        status, _ = mail.select(folder, readonly=True)
        if status != "OK":
            return None
        status, data = mail.search(None, "ALL")
        ids = data[0].split() if status == "OK" and data[0] else []
        total = len(ids)
        status, data = mail.search(None, "UNSEEN")
        unread = len(data[0].split()) if status == "OK" and data[0] else 0

        # Fetch sizes via RFC822.SIZE for all messages in one go
        total_bytes = 0
        if ids:
            id_str = b",".join(ids)
            status, size_data = mail.fetch(id_str, "(RFC822.SIZE)")
            if status == "OK" and size_data:
                for item in size_data:
                    if isinstance(item, tuple):
                        item = item[0]
                    if isinstance(item, bytes):
                        m = re.search(rb"RFC822\.SIZE (\d+)", item)
                        if m:
                            total_bytes += int(m.group(1))

        _stats_cache[folder] = (total, unread, total_bytes)
        return total, unread, total_bytes
    except Exception:
        return None

def ensure_folder(mail, folder):
    folders = list_folders(mail)
    if folder not in folders:
        status, _ = mail.create(folder)
        if status == "OK":
            print(f"  ✓ Folder '{folder}' created")
            return True
        else:
            print(f"  ✗ Could not create folder '{folder}'")
            return False
    return True

# ── Email helpers ─────────────────────────────────────────────────────────────

def get_headers(mail, uid):
    status, data = mail.fetch(uid, "(BODY.PEEK[HEADER.FIELDS (FROM DATE SUBJECT)])")
    if status != "OK" or not data or data[0] is None:
        return {}, None
    msg = email.message_from_bytes(data[0][1])
    from_h = msg.get("From", "")
    date_h = msg.get("Date", "")
    subject = msg.get("Subject", "(kein Betreff)")
    date_parsed = None
    try:
        date_parsed = parsedate_to_datetime(date_h).replace(tzinfo=None)
    except Exception:
        pass
    return {"from": from_h, "date": date_h, "subject": subject}, date_parsed

def preview_folder(mail, folder, limit=20):
    mail.select(folder, readonly=True)
    status, data = mail.search(None, "ALL")
    if status != "OK":
        return
    ids = data[0].split()
    recent = ids[-limit:] if len(ids) > limit else ids
    print(f"\n  Last {len(recent)} emails in '{folder}':")
    print(f"  {'#':<5} {'Date':<12} {'From':<35} Subject")
    print("  " + "-" * 80)
    for i, uid in enumerate(reversed(recent), 1):
        headers, date_parsed = get_headers(mail, uid)
        date_str = date_parsed.strftime("%d.%m.%Y") if date_parsed else "?"
        frm = headers.get("from", "?")[:33]
        subj = headers.get("subject", "?")[:40]
        print(f"  {i:<5} {date_str:<12} {frm:<35} {subj}")

# ── Cleanup actions ───────────────────────────────────────────────────────────

def run_cleanup(mail, folder, days, blocked_senders, staging_folder, dry_run):
    mail.select(folder, readonly=dry_run)
    status, data = mail.search(None, "ALL")
    if status != "OK":
        print("  Keine Emails gefunden.")
        return 0

    ids = data[0].split()
    cutoff = datetime.now() - timedelta(days=days) if days else None
    count = 0

    for uid in ids:
        headers, date_parsed = get_headers(mail, uid)
        frm = headers.get("from", "").lower()
        subj = headers.get("subject", "")
        reason = None

        for pattern in blocked_senders:
            if pattern.lower() in frm:
                reason = f"Absender '{pattern}'"
                break

        if not reason and cutoff and date_parsed and date_parsed < cutoff:
            reason = f"older than {days} days"

        if reason:
            uid_str = uid.decode()
            if dry_run:
                action = f"→ '{staging_folder}'" if staging_folder else "delete directly"
                print(f"    [PREVIEW] {action} | {subj[:50]} ({reason})")
            else:
                if staging_folder:
                    result = mail.copy(uid, staging_folder)
                    if result[0] == "OK":
                        mail.store(uid, "+FLAGS", "\\Deleted")
                        print(f"    → Staged: {subj[:50]}")
                    else:
                        print(f"    ✗ Copy failed: {subj[:50]}")
                        continue
                else:
                    mail.store(uid, "+FLAGS", "\\Deleted")
                    print(f"    ✗ Deleted: {subj[:50]}")
            count += 1

    if not dry_run:
        mail.expunge()
    return count

# ── Interactive menu ──────────────────────────────────────────────────────────

def build_folder_tree(folders):
    """
    Build a nested dict tree from a flat list of folder names.
    Separator is '.' or '/' depending on server convention.
    """
    tree = {}
    for f in folders:
        # detect separator: prefer '/' then '.'
        sep = "/" if "/" in f else "."
        parts = f.split(sep)
        node = tree
        for part in parts:
            node = node.setdefault(part, {"__full__": None, "__children__": {}})["__children__"]
        # store full path on the leaf
        # walk again to store full path
        node2 = tree
        for i, part in enumerate(parts):
            node2 = node2[part]
            if i == len(parts) - 1:
                node2["__full__"] = f
            node2 = node2["__children__"]
    return tree

COL_NAME_WIDTH  = 38  # chars reserved for prefix + connector + name
COL_COUNT_WIDTH =  6  # email count digits
COL_SIZE_WIDTH  =  9  # size string

def collect_subtree_stats(mail, tree):
    """Recursively collect and sum stats for all folders in a subtree.
    Returns (total_emails, total_unread, total_bytes)."""
    t, u, b = 0, 0, 0
    for name, node in tree.items():
        full_path = node.get("__full__")
        children  = node.get("__children__", {})
        if full_path:
            stats = folder_stats(mail, full_path)
            if stats:
                t += stats[0]; u += stats[1]; b += stats[2]
        if children:
            ct, cu, cb = collect_subtree_stats(mail, children)
            t += ct; u += cu; b += cb
    return t, u, b

def print_folder_tree(mail, tree, prefix="", depth=0, maxdepth=1):
    """Recursively print folders as a fixed-width table tree.
    At maxdepth, hidden children are rolled up and shown as a collapsed summary."""
    items = list(tree.items())
    for idx, (name, node) in enumerate(items):
        is_last      = (idx == len(items) - 1)
        connector    = "└── " if is_last else "├── "
        child_prefix = prefix + ("    " if is_last else "│   ")

        full_path = node.get("__full__")
        children  = node.get("__children__", {})

        # Name cell: fixed width, truncate if too long
        raw_label = prefix + connector + name
        if len(raw_label) > COL_NAME_WIDTH:
            raw_label = raw_label[:COL_NAME_WIDTH - 1] + "…"
        label = f"{raw_label:<{COL_NAME_WIDTH}}"

        # Gather stats for this node
        own_total, own_unread, own_bytes = 0, 0, 0
        if full_path:
            stats = folder_stats(mail, full_path)
            if stats:
                own_total, own_unread, own_bytes = stats

        # If children exist and we are AT maxdepth, roll them up into this row
        if children and depth >= maxdepth:
            ct, cu, cb = collect_subtree_stats(mail, children)
            own_total  += ct; own_unread += cu; own_bytes += cb
            size_str   = human_size(own_bytes)
            unread_str = f"  ✉ {own_unread}" if own_unread > 0 else ""
            child_hint = f"  [+{len(children)}]" if children else ""
            print(f"{label}  {own_total:>{COL_COUNT_WIDTH}} Emails  {size_str:>{COL_SIZE_WIDTH}}{unread_str}{child_hint}")
        else:
            if full_path:
                size_str   = human_size(own_bytes)
                unread_str = f"  ✉ {own_unread}" if own_unread > 0 else ""
                print(f"{label}  {own_total:>{COL_COUNT_WIDTH}} Emails  {size_str:>{COL_SIZE_WIDTH}}{unread_str}")
            else:
                print(label)
            if children and depth < maxdepth:
                print_folder_tree(mail, children, prefix=child_prefix,
                                  depth=depth+1, maxdepth=maxdepth)

def menu_folders(mail):
    print("\n── Mailbox Overview ──────────────────────────────")
    folders = list_folders(mail)
    tree = build_folder_tree(folders)

    depth_input = input("Max depth to show [1, 0=all]: ").strip()
    maxdepth = int(depth_input) if depth_input.isdigit() else 1
    if maxdepth == 0:
        maxdepth = 9999

    print()
    print_folder_tree(mail, tree, maxdepth=maxdepth)

    # Grand totals — iterate flat over every known folder path, bypass tree logic
    grand_total, grand_unread, grand_size = 0, 0, 0
    folder_breakdown = []
    for f in folders:
        stats = folder_stats(mail, f)
        if stats:
            grand_total  += stats[0]
            grand_unread += stats[1]
            grand_size   += stats[2]
            if stats[2] > 0:
                folder_breakdown.append((f, stats[0], stats[2]))

    unread_str = f"  ({grand_unread} ungelesen)" if grand_unread > 0 else ""
    print(f"\n  Total: {grand_total} Emails  {human_size(grand_size)}{unread_str}")
    print(f"  ({len(folders)} folders scanned)")

    # Optional: show all non-empty folders sorted by size for verification
    show_detail = input("\n  Show all non-empty folders sorted by size? (y/n) [n]: ").strip().lower()
    if show_detail in ("y", "j"):
        folder_breakdown.sort(key=lambda x: x[2], reverse=True)
        print(f"\n  {'Folder':<45} {'Emails':>7}  {'Size':>9}")
        print("  " + "─" * 65)
        for fname, fcount, fbytes in folder_breakdown:
            print(f"  {fname:<45} {fcount:>7}  {human_size(fbytes):>9}")
        print("  " + "─" * 65)
        print(f"  {'TOTAL':<45} {grand_total:>7}  {human_size(grand_size):>9}")

def menu_preview(mail):
    folders = list_folders(mail)
    print("\nAvailable folders:", ", ".join(folders))
    folder = input("Folder to preview [INBOX]: ").strip() or "INBOX"
    limit = input("How many to show? [20]: ").strip()
    limit = int(limit) if limit.isdigit() else 20
    preview_folder(mail, folder, limit)

def menu_cleanup(mail, provider):
    print("\n── Cleanup-Assistent ─────────────────────────────")
    folders = list_folders(mail)
    print("Available folders:", ", ".join(folders))
    folder = input("Which folder to clean? [INBOX]: ").strip() or "INBOX"

    days_input = input("Delete emails older than X days (empty = skip): ").strip()
    days = int(days_input) if days_input.isdigit() else None

    print("Block senders/domains (comma-separated, empty = none):")
    print("  Example: @newsletter.de, noreply@spam.com")
    blocked_input = input("  > ").strip()
    blocked = [b.strip() for b in blocked_input.split(",") if b.strip()] if blocked_input else []

    default_staging = provider["folder_map"].get("TRASH", "To-Be-Deleted")
    staging_input = input(f"Staging folder (empty = delete directly) [{default_staging}]: ").strip()
    staging = staging_input if staging_input else default_staging
    if staging and not ensure_folder(mail, staging):
        staging = None

    print("\n── Preview (no changes) ──────────────────────────")
    count = run_cleanup(mail, folder, days, blocked, staging, dry_run=True)
    print(f"\n  → {count} emails would be processed.")

    if count == 0:
        print("  Nothing to do.")
        return

    confirm = input("\nExecute now? (yes/no): ").strip().lower()
    if confirm in ("yes", "y", "ja", "j"):
        print("\n── Executing ─────────────────────────────────────")
        done = run_cleanup(mail, folder, days, blocked, staging, dry_run=False)
        dest = f"'{staging}'" if staging else "deleted"
        print(f"\n✓ {done} emails moved to {dest}.")
    else:
        print("  Cancelled.")

def menu_create_folder(mail):
    name = input("Name of the new folder: ").strip()
    if not name:
        print("  No name entered.")
        return
    if ensure_folder(mail, name):
        print(f"  ✓ '{name}' is ready.")

def reconnect(user, password, provider):
    """Re-establish IMAP connection silently."""
    global _stats_cache
    try:
        mail = imaplib.IMAP4_SSL(provider["host"], provider["port"])
        mail.login(user, password)
        _stats_cache = {}
        return mail
    except Exception as e:
        print(f"  ✗ Reconnect failed: {e}")
        return None

def main():
    print("=" * 52)
    print("  IMAP Mailbox Manager")
    print("=" * 52)
    mail, user, password, provider = connect()
    _creds = {"user": user, "password": password}

    while True:
        print("\n── Main Menu ─────────────────────────────────────")
        print("  1  Show folders & statistics")
        print("  2  Preview emails in folder")
        print("  3  Run cleanup")
        print("  4  Create new folder")
        print("  0  Quit")
        choice = input("\nChoice: ").strip()

        if choice == "0":
            try:
                mail.logout()
            except Exception:
                pass
            print("\nGoodbye.")
            break

        # Wrap each menu action — reconnect transparently on dropped connection
        action = {
            "1": menu_folders,
            "2": menu_preview,
            "3": lambda m: menu_cleanup(m, provider),
            "4": menu_create_folder,
        }.get(choice)

        if action:
            try:
                action(mail)
            except (imaplib.IMAP4.abort, imaplib.IMAP4.error, OSError) as e:
                print(f"\n  ⚠ Connection lost ({e.__class__.__name__}), reconnecting …")
                mail = reconnect(_creds["user"], _creds["password"], provider)
                if mail:
                    print("  ✓ Reconnected — please retry the action.")
                else:
                    print("  ✗ Reconnect failed, exiting.")
                    break
        else:
            print("  Invalid choice.")

if __name__ == "__main__":
    main()
