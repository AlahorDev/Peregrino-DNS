@echo off
chcp 65001 >nul
cd /d "%~dp0.."
title Compilando o Peregrino DNS
set "LOG=%CD%\compilar_log.txt"
taskkill /IM "Peregrino DNS.exe" /F >nul 2>&1
if exist "dist\Peregrino DNS.exe" del /f /q "dist\Peregrino DNS.exe" >nul 2>&1
if exist "dist\Peregrino DNS.exe" goto aberto
echo Compilando o Peregrino DNS > "%LOG%"

echo.
echo  [1/2] Instalando as ferramentas... (aguarde)
python -m pip install --upgrade pip >> "%LOG%" 2>&1
python -m pip install -r requirements.txt pyinstaller >> "%LOG%" 2>&1
if errorlevel 1 goto erro

echo  [2/2] Gerando o Peregrino DNS.exe... (leva de 2 a 5 minutos, NAO feche esta janela)
python -m PyInstaller --noconfirm --clean --onefile --windowed --uac-admin --name "Peregrino DNS" --icon icone.ico --version-file "build-tools\version_info.txt" --add-data "ui;ui" --add-data "icone.ico;." --collect-all webview --hidden-import pystray._win32 peregrino_dns.py >> "%LOG%" 2>&1
if errorlevel 1 goto erro
if not exist "dist\Peregrino DNS.exe" goto erro

echo.
echo  ==========================================
echo   PRONTO! O programa esta na pasta "dist":
echo   dist\Peregrino DNS.exe
echo  ==========================================
explorer dist
pause
exit /b 0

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
