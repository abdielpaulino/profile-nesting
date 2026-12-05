@echo off
REM ==========================================================================
REM  gerar_exe.bat - Cria o arquivo PlanoDeCorte.exe com o PyInstaller.
REM
REM  Como usar: de dois cliques neste arquivo, ou no terminal do VS Code:
REM      .\gerar_exe.bat
REM
REM  O .exe fica na pasta "dist". Ele funciona em outros PCs com Windows,
REM  mesmo sem o Python instalado.
REM ==========================================================================

REM Vai para a pasta onde este arquivo esta (a pasta do projeto).
cd /d "%~dp0"

REM Ativa o ambiente virtual (as bibliotecas do projeto estao nele).
if not exist ".venv\Scripts\activate.bat" (
    echo Ambiente virtual .venv nao encontrado. Veja o README, secao Instalacao.
    pause
    exit /b 1
)
call .venv\Scripts\activate.bat

REM Roda os testes antes: nao faz sentido gerar um .exe com o calculo errado.
python -m pytest -q
if errorlevel 1 (
    echo.
    echo Os testes falharam. Corrija antes de gerar o .exe.
    pause
    exit /b 1
)

REM Opcoes do PyInstaller:
REM   --onefile        tudo num unico arquivo .exe
REM   --windowed       sem a janela preta do terminal atras do programa
REM   --name           nome do arquivo gerado
REM   --collect-data   inclui os arquivos de tema do CustomTkinter
REM   --noconfirm      substitui o .exe anterior sem perguntar
pyinstaller --noconfirm --onefile --windowed --name PlanoDeCorte --collect-data customtkinter main.py
if errorlevel 1 (
    echo.
    echo Erro ao gerar o .exe. Veja as mensagens acima.
    pause
    exit /b 1
)

echo.
echo Pronto! O programa esta em: dist\PlanoDeCorte.exe
pause
