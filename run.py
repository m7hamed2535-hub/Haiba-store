"""Start HAIBA BRAND on this device:  python run.py
Works on a computer and in Pydroid 3 on Android."""
import getpass
import os
import sys

from app import create_app, db, security

app = create_app()


def first_owner():
    """Create the owner account the first time, asking in the console."""
    with app.app_context():
        if db.one("SELECT 1 FROM admins"):
            return
        print("\nNo owner account yet. Create one now.")
        while True:
            try:
                username = input("Choose a username: ").strip()
                ask = getpass.getpass if sys.stdin.isatty() else input
                password = ask(f"Choose a password (at least {security.MIN_PASSWORD} characters): ")
                if ask("Type it again: ") != password:
                    print("The passwords do not match.\n")
                    continue
                security.create_admin(username, password)
                print("Owner account created.\n")
                return
            except ValueError as exc:
                print(exc, "\n")
            except (EOFError, KeyboardInterrupt):
                print("\nSkipped. Run  python manage.py  to create the account later.")
                return


if __name__ == "__main__":
    first_owner()
    port = int(os.environ.get("PORT", "5000"))
    # 127.0.0.1 = this device only. Set HAIBA_HOST=0.0.0.0 to open it to your Wi-Fi.
    host = os.environ.get("HAIBA_HOST", "127.0.0.1")
    print(f"Store:      http://127.0.0.1:{port}")
    print(f"Dashboard:  http://127.0.0.1:{port}{app.config['ADMIN_PATH']}")
    app.run(host=host, port=port, debug=False, use_reloader=False)
