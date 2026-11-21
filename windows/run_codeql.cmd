@echo off
rem Workload C on a Windows host. Restarts the runner after a crash until the deadline;
rem the runner resumes where it stopped. Start it from Task Scheduler so it survives logoff.
rem Usage: windows\run_codeql.cmd DEADLINE_EPOCH [host=laptop] [end=front] [workers=3] [threads=4] [ram=3500]
setlocal
cd /d "%~dp0.."
set "DEADLINE=%~1"
if "%DEADLINE%"=="" (echo usage: run_codeql.cmd DEADLINE_EPOCH [host] [end] [workers] [threads] [ram] & exit /b 2)
set "HOST=%~2"
if "%HOST%"=="" set HOST=laptop
set "END=%~3"
if "%END%"=="" set END=front
set "WORKERS=%~4"
if "%WORKERS%"=="" set WORKERS=3
set "THREADS=%~5"
if "%THREADS%"=="" set THREADS=4
set "RAM=%~6"
if "%RAM%"=="" set RAM=3500
set /a TRIES=0
:loop
python tcprobe.py codeql --host %HOST% --end %END% --workers %WORKERS% --threads %THREADS% --ram %RAM% --deadline %DEADLINE% >> results\codeql_%HOST%.log 2>&1
if %ERRORLEVEL%==0 (
  echo C_FINISHED>> results\codeql_%HOST%.log
  goto :eof
)
set /a TRIES+=1
echo C_EXITED_%ERRORLEVEL% try %TRIES%>> results\codeql_%HOST%.log
if %TRIES% GEQ 20 goto :eof
timeout /t 30 /nobreak >nul
goto loop
