# AllWins

## Install (Windows)

Get one file from `dist/` and run it:

- `AllWins_Install.cmd`: double-click it, or
- `AllWins_Install.ps1`: right-click it and choose **Run with PowerShell**, or run
  `powershell -NoProfile -ExecutionPolicy Bypass -File AllWins_Install.ps1`

The app code is embedded in the file. The installer:
1. installs Python 3.11 with winget if Python 3.10+ is missing
2. unpacks to `%LOCALAPPDATA%\AllWins\allwins`
3. runs `pip install -r requirements.txt` (needs internet: about 1 GB for torch/OpenCV/PyQt6)
4. creates Desktop and Start Menu shortcuts
5. asks whether to start with Windows and whether to launch now

Unattended: `... -File AllWins_Install.ps1 -Quiet [-AutoStart] [-NoLaunch]`

Reinstalling keeps `models/`, `training_data/` and `logs/`.

## Layout

```
src/         Python source (run: cd src && python main.py)
installer/   install.ps1 (installer logic), build_installer.py
assets/      AllWins.ico
dist/        generated installers (commit after every rebuild)
```

## Rebuild the installer

After changing anything in `src/`, `requirements.txt` or `installer/install.ps1`:

```
python3 allwins/installer/build_installer.py
```
