@echo off
cd /d "%~dp0"
echo ==============================================
echo   YETI NA QUADZIE - paczka dla testerow
echo   (tylko gra, bez edytora, ok. 17 MB)
echo ==============================================
if not exist yeti_demo.py (
  echo Brak pliku yeti_demo.py w tym folderze.
  echo Wrzuc ten skrypt do folderu gry, obok yeti_demo.py.
  goto blad
)
echo.
echo Sprawdzam poziomy z poziomy\kampania.txt...
set BRAK=0
for /f "usebackq eol=# delims=" %%L in ("poziomy\kampania.txt") do (
  if not exist "poziomy\%%L" (
    echo BRAKUJE POZIOMU: poziomy\%%L
    set BRAK=1
  )
)
if "%BRAK%"=="1" goto blad
echo.
echo [1/3] Instaluje narzedzia (pygame-ce i PyInstaller)...
python -m pip install --upgrade pygame-ce pyinstaller
if errorlevel 1 goto blad
echo.
echo [2/3] Buduje YetiDemo.exe (to potrwa okolo minuty)...
python -m PyInstaller --noconfirm --onefile --windowed --icon yeti.ico --add-data "czcionki;czcionki" --add-data "teksty;teksty" --name YetiDemo yeti_demo.py
if errorlevel 1 goto blad
echo.
echo [3/3] Sklada folder i zip...
set OUT=YetiNaQuadzie
set ZIP=YetiNaQuadzie_1.0.16_gra.zip
if exist "paczka" rmdir /s /q "paczka"
mkdir "paczka\%OUT%"
copy /y dist\YetiDemo.exe "paczka\%OUT%\" >nul
xcopy poziomy "paczka\%OUT%\poziomy\" /e /i /y >nul
if exist "paczka\%OUT%\poziomy\test" rmdir /s /q "paczka\%OUT%\poziomy\test"
if exist "paczka\%OUT%\poziomy\czesci" rmdir /s /q "paczka\%OUT%\poziomy\czesci"
if exist grafiki xcopy grafiki "paczka\%OUT%\grafiki\" /e /i /y >nul
if exist czcionki xcopy czcionki "paczka\%OUT%\czcionki\" /e /i /y >nul
if exist teksty xcopy teksty "paczka\%OUT%\teksty\" /e /i /y >nul
if exist muzyka xcopy muzyka "paczka\%OUT%\muzyka\" /e /i /y >nul
copy /y yeti_ikona.png "paczka\%OUT%\" >nul
if exist CZYTAJ_TO.txt copy /y CZYTAJ_TO.txt "paczka\%OUT%\" >nul
if exist ZMIANY_1.0.16.txt copy /y ZMIANY_1.0.16.txt "paczka\%OUT%\" >nul
if exist YetiNaQuadzie_zmiany_1.0.15-1.0.16.pdf copy /y YetiNaQuadzie_zmiany_1.0.15-1.0.16.pdf "paczka\%OUT%\" >nul
set BRAK=0
for /f "usebackq eol=# delims=" %%L in ("poziomy\kampania.txt") do (
  if not exist "paczka\%OUT%\poziomy\%%L" (
    echo NIE SKOPIOWANO POZIOMU: %%L
    set BRAK=1
  )
)
if "%BRAK%"=="1" goto blad
if exist "%ZIP%" del /q "%ZIP%"
powershell -NoProfile -Command "Compress-Archive -Path 'paczka\%OUT%' -DestinationPath '%ZIP%'"
if errorlevel 1 goto blad
echo.
echo ==============================================
echo   GOTOWE! Plik: %ZIP%
echo   Wyslij go testerom razem z instrukcja.
echo ==============================================
for %%A in ("%ZIP%") do echo   Rozmiar: %%~zA bajtow
explorer /select,"%ZIP%"
pause
exit /b 0
:blad
echo.
echo Cos poszlo nie tak. Zrob zrzut ekranu tego okna i wyslij go.
pause
exit /b 1
