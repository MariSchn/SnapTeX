@echo off
:: Same as run_ollama.bat, but always with the model the benchmark in bench/
:: picked, glm-ocr:q8_0, whatever .env says.
cd /d "%~dp0.."

for /f "usebackq tokens=1,* delims==" %%A in (".env") do set "%%A=%%~B"

set "MODEL_NAME=glm-ocr:q8_0"
if not "%~1"=="" set "MODEL_NAME=%~1"

ollama list >nul 2>&1 && goto :ready
start "" ollama serve
:wait
timeout /t 1 /nobreak >nul
ollama list >nul 2>&1 || goto :wait
:ready

ollama pull %MODEL_NAME%
uv run main.py
