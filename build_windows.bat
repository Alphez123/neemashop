@echo off
setlocal
echo Installing build dependencies...
py -m pip install --upgrade pip
py -m pip install -r requirements.txt
py -m pip install pyinstaller
echo Building Neema Shop...
py -m PyInstaller --noconfirm --clean --windowed --name NeemaShop --add-data "data;data" main.py
echo.
echo Build complete.
echo EXE: dist\NeemaShop\NeemaShop.exe
pause
