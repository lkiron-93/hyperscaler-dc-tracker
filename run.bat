@echo off
echo ============================================
echo  Hyperscaler Data Center Tracker v2.0
echo ============================================
echo.
echo Starting Data Center Tracker...
echo.
cd /d "%~dp0"
python -m streamlit run app.py
echo.
echo ============================================
echo Data Center Tracker closed.
echo ============================================
pause
