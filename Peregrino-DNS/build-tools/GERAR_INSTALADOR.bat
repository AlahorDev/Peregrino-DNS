@echo off
chcp 65001 >nul
cd /d "%~dp0.."
title Gerando o instalador do Peregrino DNS
set "LOG=%CD%\compilar_log.txt"
taskkill /IM "Peregrino DNS.exe" /F >nul 2>&1
if exist "dist\Peregrino DNS.exe" del /f /q "dist\Peregrino DNS.exe" >nul 2>&1
if exist "dist\Peregrino DNS.exe" goto aberto
echo Gerando instalador > "%LOG%"

echo.
echo  [1/3] Instalando as ferramentas... aguarde
python -m pip install --upgrade pip >> "%LOG%" 2>&1
python -m pip install -r requirements.txt pyinstaller >> "%LOG%" 2>&1
if errorlevel 1 goto erro

echo  [2/3] Gerando o Peregrino DNS.exe... 2 a 5 minutos, NAO feche esta janela
python -m PyInstaller --noconfirm --clean --onefile --windowed --uac-admin --name "Peregrino DNS" --icon icone.ico --version-file "build-tools\version_info.txt" --add-data "ui;ui" --add-data "icone.ico;." --collect-all webview --hidden-import pystray._win32 peregrino_dns.py >> "%LOG%" 2>&1
if errorlevel 1 goto erro
if not exist "dist\Peregrino DNS.exe" goto erro

echo  [3/3] Montando o instalador...
set ISCC=
if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if exist "%ProgramFiles%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if exist "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" set "ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
if defined ISCC goto temInno
echo        Instalando o Inno Setup, ferramenta gratuita que monta instaladores...
winget install -e --id JRSoftware.InnoSetup --accept-package-agreements --accept-source-agreements >> "%LOG%" 2>&1
if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if exist "%ProgramFiles%\Inno Setup 6\ISCC.exe" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if exist "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" set "ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
:temInno
if not defined ISCC goto semInno
"%ISCC%" "build-tools\instalador.iss" >> "%LOG%" 2>&1
if errorlevel 1 goto erro

echo.
echo  ==============================================
echo   PRONTO! O instalador esta na pasta "instalador":
echo   Peregrino-DNS-Instalador-2.0.exe
echo  ==============================================
explorer instalador
pause
exit /b 0

:semInno
echo.
echo  Nao consegui instalar o Inno Setup sozinho.
echo  Baixe em https://jrsoftware.org/isdl.php , instale e rode este arquivo de novo.
pause
exit /b 1

:aberto
echo.
echo  O Peregrino DNS esta aberto e trava a atualizacao.
echo  Feche ele pela bandeja, perto do relogio: botao direito no falcao, Sair.
echo  Depois rode este arquivo de novo.
pause
exit /b 1

:erro
echo.
echo  Deu erro. Os detalhes estao no arquivo compilar_log.txt, na pasta raiz do projeto.
pause
exit /b 1
