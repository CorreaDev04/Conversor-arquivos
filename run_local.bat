@echo off
setlocal
cd /d "%~dp0"

where python >nul 2>nul
if %errorlevel%==0 (
    python app.py
    goto :end
)

where py >nul 2>nul
if %errorlevel%==0 (
    py -3 app.py
    goto :end
)

echo Python nao foi encontrado. Instale Python para rodar o codigo fonte,
echo ou gere/use o executavel com build_exe.bat.
pause

:end
endlocal
