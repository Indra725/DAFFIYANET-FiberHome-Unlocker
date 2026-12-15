@echo off
REM Build EXE di Windows 10/11
python -m pip install -r requirements.txt
python -m PyInstaller --onefile --windowed --name DAFFIYANET_FiberHome_Unlocker main.py
echo EXE ada di folder dist\
pause
