@echo off
setlocal
cd /d "%~dp0"

set "PYTHON_CMD="
where python >nul 2>nul
if %errorlevel%==0 set "PYTHON_CMD=python"

if "%PYTHON_CMD%"=="" (
    where py >nul 2>nul
    if %errorlevel%==0 set "PYTHON_CMD=py -3"
)

if "%PYTHON_CMD%"=="" (
    echo Python nao foi encontrado. Instale Python somente na maquina de build.
    pause
    exit /b 1
)

echo Instalando dependencias...
%PYTHON_CMD% -m pip install -r requirements.txt

echo Gerando executavel NexaFlowConverter.exe...
%PYTHON_CMD% -m PyInstaller --clean --noconfirm NexaFlowConverter.spec

echo.
echo Build concluido. Distribua a pasta completa dist\NexaFlowConverter.
pause
endlocal
