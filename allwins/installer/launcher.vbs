' AllWins — silent launcher (no console window)
Dim sh : Set sh = CreateObject("WScript.Shell")
Dim appDir : appDir = sh.RegRead("HKCU\Software\AllWins\InstallDir")
sh.CurrentDirectory = appDir
sh.Run "pythonw -m pip install -q -r requirements.txt >nul 2>&1", 0, True
sh.Run "pythonw main.py", 0, False
