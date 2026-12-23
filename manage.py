"""Owner tasks:  python manage.py  (shows a menu)  or  python manage.py <task>"""
import getpass
import shutil
import sys
import zipfile
from datetime import datetime
from pathlib import Path

from app import ROOT, create_app, db, security

app = create_app()


def create_admin():
    """Create the owner account, or reset its password."""
    username = input("Username: ")
    ask = getpass.getpass if sys.stdin.isatty() else input
    password = ask(f"New password (at least {security.MIN_PASSWORD} characters): ")
    if ask("Type it again: ") != password:
        sys.exit("The passwords do not match.")
    try:
        security.create_admin(username, password)
    except ValueError as exc:
        sys.exit(str(exc))
    print("Saved.")


def backup():
    """Save the database and uploaded photos into one zip file."""
    data = Path(app.config["DATABASE"]).parent
    target = ROOT / f"haiba-backup-{datetime.now():%Y%m%d-%H%M}.zip"
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
        for path in data.rglob("*"):
            if path.is_file() and path.name != "secret_key":
                z.write(path, path.relative_to(data))
    print("Backup written to", target)


def remove_samples():
    """Delete the sample products and sample lookbook entries."""
    from app.seed import remove_samples as remove
    remove()
    print("Samples removed.")


TASKS = {"create-admin": create_admin, "backup": backup, "remove-samples": remove_samples}

if __name__ == "__main__":
    name = sys.argv[1] if len(sys.argv) > 1 else None
    if name is None:
        names = list(TASKS)
        for i, key in enumerate(names, 1):
            print(f"{i}. {key} - {TASKS[key].__doc__}")
        choice = input("Number: ").strip()
        name = names[int(choice) - 1] if choice.isdigit() and 0 < int(choice) <= len(names) else ""
    if name not in TASKS:
        sys.exit("Unknown task. Choose one of: " + ", ".join(TASKS))
    with app.app_context():
        TASKS[name]()
