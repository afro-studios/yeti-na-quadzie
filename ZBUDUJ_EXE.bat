@echo off
cd /d "%~dp0"
echo ==============================================
echo   YETI NA QUADZIE - budowanie plikow .exe
echo ==============================================
echo.
echo Instaluje narzedzia (pygame-ce i PyInstaller)...
python -m pip install --upgrade pygame-ce pyinstaller
if errorlevel 1 goto blad
echo.
python budowa_dystrybucji.py --cele gra,edytor,dev
if errorlevel 1 goto blad
echo.
echo ==============================================
echo   Skopiuj caly gotowy folder na inny komputer
echo   i uruchom YetiDemo.exe. Python nie jest potrzebny.
echo ==============================================
explorer "%cd%"
pause
exit /b 0
:blad
echo.
echo Cos poszlo nie tak. Zrob zrzut ekranu tego okna i wyslij go.
pause
exit /b 1
