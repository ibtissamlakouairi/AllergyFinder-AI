@echo off
chcp 65001 >nul
title AllergyFinder AI — Lancement Windows
echo ======================================================
echo   AllergyFinder AI — DISCOVER MORE. WORRY LESS.
echo   Master Data ^& IA — INPT
echo ======================================================
echo.

cd /d "%~dp0"

if exist ".venv\Scripts\python.exe" (
    set "PY=.venv\Scripts\python.exe"
    echo [OK] Environnement virtuel detecte : .venv
) else (
    where py >nul 2>nul
    if %ERRORLEVEL%==0 (
        echo [INFO] Creation de l'environnement virtuel avec Python 3.12...
        py -3.12 -m venv .venv 2>nul || py -m venv .venv
    ) else (
        echo [INFO] Creation de l'environnement virtuel avec python...
        python -m venv .venv
    )
    if not exist ".venv\Scripts\python.exe" (
        echo [ERREUR] Impossible de creer .venv. Verifiez que Python 3.12+ est installe.
        pause
        exit /b 1
    )
    set "PY=.venv\Scripts\python.exe"
    echo [INFO] Installation des dependances...
    "%PY%" -m pip install --upgrade pip
    "%PY%" -m pip install -r requirements.txt
    if %ERRORLEVEL% neq 0 (
        echo [ERREUR] Echec d'installation des dependances.
        pause
        exit /b 1
    )
)

echo.
echo [INFO] Lancement de Streamlit (Ctrl+C pour arreter)...
"%PY%" -m streamlit run app.py
pause
