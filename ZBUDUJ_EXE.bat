@echo off
cd /d "%~dp0"
echo ==============================================
echo   YETI NA QUADZIE - budowanie plikow .exe
echo ==============================================
if not exist yeti_na_quadzie.py (
  echo Brak pliku yeti_na_quadzie.py w tym folderze.
  echo Wrzuc ten skrypt do folderu gry, obok yeti_na_quadzie.py.
  goto blad
)
echo.
echo [1/5] Instaluje narzedzia (pygame-ce i PyInstaller)...
python -m pip install --upgrade pygame-ce pyinstaller
if errorlevel 1 goto blad
echo.
echo [2/5] Buduje YetiDemo.exe (to potrwa okolo minuty)...
python -m PyInstaller --noconfirm --onefile --windowed --icon yeti.ico --add-data "czcionki;czcionki" --add-data "teksty;teksty" --name YetiDemo yeti_demo.py
if errorlevel 1 goto blad
echo.
echo [3/5] Buduje YetiEdytor.exe...
python -m PyInstaller --noconfirm --onefile --windowed --icon yeti.ico --add-data "czcionki;czcionki" --name YetiEdytor yeti_edytor.py
if errorlevel 1 goto blad
echo.
echo [4/5] Buduje YetiDemo_DEV.exe (wersja deweloperska)...
python -m PyInstaller --noconfirm --onefile --windowed --icon yeti.ico --add-data "czcionki;czcionki" --add-data "teksty;teksty" --name YetiDemo_DEV yeti_dev.py
if errorlevel 1 goto blad
echo.
echo [5/5] Sklada gotowy folder...
set OUT=YetiNaQuadzie_gotowe
if exist "%OUT%" rmdir /s /q "%OUT%"
mkdir "%OUT%"
copy /y dist\YetiDemo.exe "%OUT%\" >nul
copy /y dist\YetiEdytor.exe "%OUT%\" >nul
copy /y dist\YetiDemo_DEV.exe "%OUT%\" >nul
xcopy poziomy "%OUT%\poziomy\" /e /i /y >nul
if exist grafiki xcopy grafiki "%OUT%\grafiki\" /e /i /y >nul
if exist czcionki xcopy czcionki "%OUT%\czcionki\" /e /i /y >nul
if exist teksty xcopy teksty "%OUT%\teksty\" /e /i /y >nul
if exist muzyka xcopy muzyka "%OUT%\muzyka\" /e /i /y >nul
copy /y yeti_ikona.png "%OUT%\" >nul
echo.
echo ==============================================
echo   GOTOWE! Folder: %OUT%
echo   Skopiuj caly ten folder na inny komputer
echo   i uruchom YetiDemo.exe. Python nie jest potrzebny.
echo ==============================================
explorer "%OUT%"
pause
exit /b 0
:blad
echo.
echo Cos poszlo nie tak. Zrob zrzut ekranu tego okna i wyslij go.
pause
exit /b 1
