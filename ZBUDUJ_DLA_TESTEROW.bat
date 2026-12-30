@echo off
cd /d "%~dp0"
echo ==============================================
echo   YETI NA QUADZIE - paczka dla testerow (sama gra)
echo ==============================================
echo.
echo Instaluje narzedzia (pygame-ce i PyInstaller)...
python -m pip install --upgrade pygame-ce pyinstaller
if errorlevel 1 goto blad
echo.
python budowa_dystrybucji.py --cele gra --archiwum
if errorlevel 1 goto blad
echo.
echo ==============================================
echo   Wyslij plik .zip testerom razem z instrukcja.
echo ==============================================
explorer "%cd%"
pause
exit /b 0
:blad
echo.
echo Cos poszlo nie tak. Zrob zrzut ekranu tego okna i wyslij go.
pause
exit /b 1
