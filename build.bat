@echo off
rem Fabrique ApplicationLauncher.exe a la racine du projet.
rem Il faut Python 3. Les fichiers temporaires vont dans le dossier "build".
cd /d "%~dp0"

python -m pip install --user --quiet pyinstaller
if errorlevel 1 goto erreur

python -m PyInstaller --noconfirm --clean --onefile --windowed --name ApplicationLauncher --distpath "%~dp0." --workpath "%~dp0build" --specpath "%~dp0build" "%~dp0src\launcher.py"
if errorlevel 1 goto erreur

echo.
echo Termine : ApplicationLauncher.exe est a la racine du projet.
pause
exit /b 0

:erreur
echo.
echo La fabrication a echoue. Lis le message au-dessus.
pause
exit /b 1
