@echo off
setlocal
set "OLLAMA_HOST=http://127.0.0.1:11434"
echo == GET %OLLAMA_HOST%/api/tags ==
curl -s "%OLLAMA_HOST%/api/tags" && echo.
echo == Se nao listar modelos, rode no CMD:  ollama pull llama3.1:8b-instruct ==
endlocal
