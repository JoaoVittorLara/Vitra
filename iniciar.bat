@echo off
rem Abre a tela do Vitra. De dois cliques neste arquivo.
rem O servidor so aceita conexao desta maquina (127.0.0.1). Para parar, feche esta janela.
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" goto sem_ambiente
echo Abrindo o Vitra em http://127.0.0.1:8000 ...
".venv\Scripts\python.exe" api.py
goto fim

:sem_ambiente
echo Nao achei o ambiente virtual em .venv
echo Crie o ambiente com os comandos da secao "Como executar" do README.

:fim
pause
