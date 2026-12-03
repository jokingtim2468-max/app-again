"""Greenhouse Admin launcher (Windows).

Run once:      python admin_launcher.py --install
  - adds Greenhouse Admin to Windows startup (current user only, no admin rights)
  - starts it now
Run normally:  python admin_launcher.py      -> just starts the admin app
Remove:        python admin_launcher.py --uninstall

The admin app itself must already be installed with greenhouse-admin-setup.exe
(from the GitHub release). This script only launches it and manages startup.
"""
import os
import subprocess
import sys

APP_NAME = "Greenhouse Admin"
EXE = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Greenhouse Admin", "greenhouse-admin.exe")
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def fail(msg):
    print(msg)
    input("Press Enter to close.")
    sys.exit(1)


def launch():
    if not os.path.isfile(EXE):
        fail(f"Greenhouse Admin is not installed.\nExpected: {EXE}\n"
             "Download greenhouse-admin-setup.exe from the GitHub release and run it first.")
    subprocess.Popen([EXE], cwd=os.path.dirname(EXE), close_fds=True)


def set_startup(enable):
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
        if enable:
            winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, f'"{EXE}"')
            print("Added to startup: Greenhouse Admin will open when you sign in to Windows.")
        else:
            try:
                winreg.DeleteValue(key, APP_NAME)
                print("Removed from startup.")
            except FileNotFoundError:
                print("It was not in startup.")


if __name__ == "__main__":
    if sys.platform != "win32":
        fail("This launcher is for Windows.")
    arg = sys.argv[1] if len(sys.argv) > 1 else ""
    if arg == "--install":
        if not os.path.isfile(EXE):
            launch()  # shows the not-installed message
        set_startup(True)
        launch()
    elif arg == "--uninstall":
        set_startup(False)
    else:
        launch()
