@echo off
set "ROOT=D:\Agent-Gateway"
set "PATH=%ROOT%\.aenv;%ROOT%\.aenv\Library\bin;%ROOT%\.aenv\Scripts;%PATH%"
cd /d "%ROOT%"
start "Bank API" cmd /k python -m uvicorn mock_apis.bank:app --port 8001
start "Insurance API" cmd /k python -m uvicorn mock_apis.insurance:app --port 8002
start "Gateway" cmd /k python -m uvicorn gateway.main:app --port 8000