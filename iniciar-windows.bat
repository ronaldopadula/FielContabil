@echo off
chcp 65001 >nul
cd /d "%~dp0"
setlocal enabledelayedexpansion
set "PY="

rem O Python pode estar registrado de varias formas. Tenta cada uma.
rem 1) o lancador oficial py.exe, que vem com o instalador padrao
py -3 -c "import sys" >nul 2>&1 && set "PY=py -3"

rem 2) python no PATH. Cuidado: o Windows traz um atalho falso que so abre
rem    a Microsoft Store, entao exige-se que ele realmente execute algo.
if not defined PY python -c "import sys" >nul 2>&1 && set "PY=python"
if not defined PY python3 -c "import sys" >nul 2>&1 && set "PY=python3"

rem 3) instalacoes comuns fora do PATH
if not defined PY for %%D in (
  "%LOCALAPPDATA%\Programs\Python"
  "%ProgramFiles%"
  "%ProgramFiles(x86)%"
  "C:\"
) do (
  if not defined PY for /d %%P in ("%%~D\Python3*") do (
    if not defined PY if exist "%%~P\python.exe" set "PY=%%~P\python.exe"
  )
)

if not defined PY goto semPython

echo Iniciando. Nao feche esta janela enquanto estiver usando o sistema.
echo.
%PY% app.py
echo.
echo Sistema encerrado.
pause
exit /b 0

:semPython
echo ============================================================
echo   Python 3 nao foi encontrado neste computador.
echo ============================================================
echo.
echo   Sem ele, use a versao que nao precisa de instalacao:
echo   de dois cliques em  Escrituracao-CMA.html
echo   (abre direto no navegador, com os mesmos dados)
echo.
echo   Se preferir instalar o Python:
echo     1. Acesse  https://www.python.org/downloads/
echo     2. Baixe a versao para Windows e execute o instalador
echo     3. Na primeira tela, MARQUE a caixa
echo        "Add python.exe to PATH"
echo     4. Conclua e rode este arquivo novamente
echo.
pause
exit /b 1
