@echo off
REM ============================================================
REM  Construction de l'exécutable portable Jarvis.exe (Windows)
REM
REM  Usage :
REM     build.bat            -> build LEGER  (~150-300 Mo, sans MusicGen)
REM     build.bat complet    -> build COMPLET (~4-5 Go, avec MusicGen)
REM
REM  À lancer depuis le venv du projet :
REM     .\venv\Scripts\Activate.ps1  (ou activate.bat)
REM ============================================================
setlocal

set MODE=%1
if "%MODE%"=="" set MODE=leger
set JARVIS_BUILD=%MODE%

echo.
echo === Build Jarvis.exe — mode : %MODE% ===
echo.

REM PyInstaller est un outil de build : installe seulement si absent.
pip show pyinstaller >nul 2>&1 || pip install pyinstaller

REM Nettoyage des restes d'un build precedent.
if exist build rmdir /s /q build
if exist dist rmdir /s /q dist

pyinstaller jarvis.spec --noconfirm
if errorlevel 1 (
    echo.
    echo *** ECHEC du build — voir les messages ci-dessus ***
    exit /b 1
)

echo.
echo ============================================================
echo  Termine ! Dossier portable : dist\Jarvis\
echo  Lancer :  dist\Jarvis\Jarvis.exe
echo.
echo  Rappel : Ollama (et ComfyUI pour les images) doivent etre
echo  installes sur la machine cible — voir docs\05-PORTABLE.md
echo ============================================================
endlocal
