@echo off
setlocal EnableExtensions
title MedMonitor Home Launcher
cd /d "%~dp0"

if not exist ".env" if exist ".env.example" copy /y ".env.example" ".env" >nul

set "APP_PORT=8080"
if exist ".env" for /f "usebackq eol=# tokens=1,* delims==" %%A in (".env") do if /i "%%A"=="APP_PORT" set "APP_PORT=%%B"

where docker >nul 2>&1
if errorlevel 1 if exist "%ProgramFiles%\Docker\Docker\resources\bin\docker.exe" set "PATH=%ProgramFiles%\Docker\Docker\resources\bin;%PATH%"

where docker >nul 2>&1
if errorlevel 1 goto :try_local_go

echo [MedMonitor] Checking Docker daemon...
docker info >nul 2>&1
if errorlevel 1 goto :start_docker_desktop
goto :run_docker

:start_docker_desktop
if exist "%ProgramFiles%\Docker\Docker\Docker Desktop.exe" echo [MedMonitor] Starting Docker Desktop...
if exist "%ProgramFiles%\Docker\Docker\Docker Desktop.exe" start "" "%ProgramFiles%\Docker\Docker\Docker Desktop.exe"
set /a WAIT_DOCKER=0
:wait_docker_loop
docker info >nul 2>&1
if not errorlevel 1 goto :run_docker
set /a WAIT_DOCKER+=1
if %WAIT_DOCKER% GEQ 30 goto :docker_timeout
timeout /t 2 /nobreak >nul
goto :wait_docker_loop

:docker_timeout
echo [MedMonitor] ERROR: Docker daemon is not running. Start Docker Desktop and try again.
pause
exit /b 1

:run_docker
echo [MedMonitor] Starting PostgreSQL and MedMonitor server via Docker Compose...
docker compose up -d --build
if not errorlevel 1 goto :wait_ready
echo [MedMonitor] ERROR: docker compose up failed.
pause
exit /b 1

:try_local_go
where go >nul 2>&1
if errorlevel 1 if exist "%ProgramFiles%\Go\bin\go.exe" set "PATH=%ProgramFiles%\Go\bin;%PATH%"

where go >nul 2>&1
if errorlevel 1 goto :no_runtime

echo [MedMonitor] Docker not found. Starting local Go server...
if exist ".env" for /f "usebackq eol=# tokens=1,* delims==" %%A in (".env") do set "%%A=%%B"
if not defined DATABASE_URL set "DATABASE_URL=postgres://clinic:clinic@127.0.0.1:5432/clinic"
if not defined ADDR set "ADDR=:%APP_PORT%"
start "MedMonitor Server" /d "%~dp0backend" cmd /k go run ./cmd/server
goto :wait_ready

:no_runtime
echo [MedMonitor] ERROR: Neither Docker nor Go was found in PATH.
echo [MedMonitor] Please install Docker Desktop and run start.bat again.
pause
exit /b 1

:wait_ready
echo [MedMonitor] Waiting for server at "http://localhost:%APP_PORT%" ...
powershell -NoProfile -Command "$u='http://localhost:%APP_PORT%/readyz'; for($i=0;$i -lt 45;$i++){ try{ $r=Invoke-WebRequest -Uri $u -UseBasicParsing -TimeoutSec 2; if($r.StatusCode -eq 200){ exit 0 } } catch{}; Start-Sleep -Seconds 2 }; exit 1"
if errorlevel 1 goto :open_warn
echo [MedMonitor] Server is ready.
goto :open_browser

:open_warn
echo [MedMonitor] WARNING: Server did not respond in 90s. Opening browser anyway...

:open_browser
start "" "http://localhost:%APP_PORT%"
echo [MedMonitor] Opened "http://localhost:%APP_PORT%"
echo [MedMonitor] Demo accounts: alexey / Passw0rd! or sysadmin / Passw0rd!
pause
exit /b 0
