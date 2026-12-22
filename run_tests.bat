@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo ========================================================
echo Запуск модульных (unit) тестов EventPlanner
echo ========================================================
echo.
python -m unittest discover -s tests -v
echo.
pause
