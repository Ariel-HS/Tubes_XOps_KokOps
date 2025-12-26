@echo off
REM Local development script for KokOps (Windows)
REM Runs infrastructure in Docker, services locally for debugging

setlocal enabledelayedexpansion

REM Get script directory
set "SCRIPT_DIR=%~dp0"
set "PROJECT_ROOT=%SCRIPT_DIR%.."
set "INGESTION_DIR=%PROJECT_ROOT%\src\ingestion-service"
set "PROCESSING_DIR=%PROJECT_ROOT%\src\processing-service"
set "INFERENCE_DIR=%PROJECT_ROOT%\src\inference-service"

echo === KokOps Local Development Setup (Windows) ===
echo.

REM Parse command line argument
set "SERVICE=%~1"
if "%SERVICE%"=="" set "SERVICE=all"

REM Validate argument
if not "%SERVICE%"=="ingestion" if not "%SERVICE%"=="processing" if not "%SERVICE%"=="inference" if not "%SERVICE%"=="all" (
    echo Usage: %~nx0 [ingestion^|processing^|inference^|all]
    echo   ingestion  - Run only ingestion service
    echo   processing - Run only processing service
    echo   inference  - Run only inference service
    echo   all        - Run all services (default^)
    exit /b 1
)

REM Function-like setup for virtual environments
if "%SERVICE%"=="ingestion" goto :setup_ingestion
if "%SERVICE%"=="all" goto :setup_all
goto :setup_%SERVICE%

:setup_all
call :setup_venv "%INGESTION_DIR%" "ingestion-service"
call :setup_venv "%PROCESSING_DIR%" "processing-service"
call :setup_venv "%INFERENCE_DIR%" "inference-service"
goto :start_infrastructure

:setup_ingestion
call :setup_venv "%INGESTION_DIR%" "ingestion-service"
goto :start_infrastructure

:setup_processing
call :setup_venv "%PROCESSING_DIR%" "processing-service"
goto :start_infrastructure

:setup_inference
call :setup_venv "%INFERENCE_DIR%" "inference-service"
goto :start_infrastructure

:setup_venv
set "service_dir=%~1"
set "service_name=%~2"
echo [1/4] Setting up Python environment for %service_name%...

if not exist "%service_dir%\.venv" (
    echo   Creating virtual environment for %service_name%...
    python -m venv "%service_dir%\.venv"
)

echo   Installing dependencies for %service_name%...
call "%service_dir%\.venv\Scripts\activate.bat"
pip install -q -r "%service_dir%\requirements.txt"
call deactivate
goto :eof

:start_infrastructure
echo [2/4] Starting infrastructure (Kafka, PostgreSQL, Kafka UI)...
cd /d "%PROJECT_ROOT%"
docker compose up -d zookeeper kafka postgres kafka-ui

echo     Waiting for services to be healthy...

:wait_kafka
echo     - Waiting for Kafka...
docker compose exec -T kafka kafka-broker-api-versions --bootstrap-server localhost:9092 >nul 2>&1
if errorlevel 1 (
    timeout /t 2 /nobreak >nul
    goto :wait_kafka
)
echo     - Kafka is ready!

:wait_postgres
echo     - Waiting for PostgreSQL...
docker compose exec -T postgres pg_isready -U kokops >nul 2>&1
if errorlevel 1 (
    timeout /t 2 /nobreak >nul
    goto :wait_postgres
)
echo     - PostgreSQL is ready!

echo [3/4] Infrastructure ready!
echo.
echo === Service URLs ===
echo   Kafka UI:     http://localhost:8080
echo   PostgreSQL:   localhost:5433 (user: kokops, password: kokops_dev)
echo.

REM Common environment variables
set "KAFKA_BOOTSTRAP_SERVERS=localhost:29092"
set "KAFKA_TOPIC=btc-ticks"

REM Start services based on selection
if "%SERVICE%"=="ingestion" goto :run_ingestion
if "%SERVICE%"=="processing" goto :run_processing
if "%SERVICE%"=="inference" goto :run_inference
if "%SERVICE%"=="all" goto :run_all

:run_ingestion
echo [4/4] Starting ingestion service...
cd /d "%INGESTION_DIR%"
call .venv\Scripts\activate.bat
# pip install -r requirement.txt
set "HOST=0.0.0.0"
set "PORT=8002"
set "SERVICE_NAME=ingestion-service-local"
set "COINBASE_WS_URL=wss://ws-feed.exchange.coinbase.com"
set "COINBASE_PRODUCT_IDS=BTC-USD"
python -m uvicorn main:app --host 0.0.0.0 --port 8002 --reload
goto :eof

:run_processing
echo [4/4] Starting processing service...
cd /d "%PROCESSING_DIR%"
call .venv\Scripts\activate.bat
set "HOST=0.0.0.0"
set "PORT=8003"
set "SERVICE_NAME=processing-service-local"
set "KAFKA_CONSUMER_GROUP=processing-group-local"
set "DATABASE_URL=postgresql://kokops:kokops_dev@localhost:5433/kokops"
set "OHLC_INTERVAL_SECONDS=60"
set "OHLC_FLUSH_INTERVAL_SECONDS=10"
python -m uvicorn main:app --host 0.0.0.0 --port 8003 --reload
goto :eof

:run_inference
echo [4/4] Starting inference service...
cd /d "%INFERENCE_DIR%"
call .venv\Scripts\activate.bat
set "HOST=0.0.0.0"
set "PORT=8001"
set "SERVICE_NAME=inference-service-local"
set "DATABASE_URL=postgresql://kokops:kokops_dev@localhost:5433/kokops"
set "SMA_SHORT_WINDOW=5"
set "SMA_LONG_WINDOW=20"
set "MIN_CANDLES_REQUIRED=20"
set "DEFAULT_PRODUCT_ID=BTC-USD"
python -m uvicorn main:app --host 0.0.0.0 --port 8001 --reload
goto :eof

:run_all
echo [4/4] Starting all services (run in separate Command Prompts)
echo.
echo Run these commands in separate Command Prompt windows:
echo.
echo   Terminal 1 (Ingestion):
echo     cd %INGESTION_DIR%
echo     python -m venv .venv ^&^& .venv\Scripts\activate ^&^& pip install -q -r requirements.txt
echo     set KAFKA_BOOTSTRAP_SERVERS=localhost:29092
echo     set KAFKA_TOPIC=btc-ticks
echo     set HOST=0.0.0.0
echo     set PORT=8002
echo     set SERVICE_NAME=ingestion-service
echo     set COINBASE_WS_URL=wss://ws-feed.exchange.coinbase.com
echo     set COINBASE_PRODUCT_IDS=BTC-USD
echo     uvicorn main:app --host 0.0.0.0 --port 8002 --reload
echo.
echo   Terminal 2 (Processing):
echo     cd %PROCESSING_DIR%
echo     python -m venv .venv ^&^& .venv\Scripts\activate ^&^& pip install -q -r requirements.txt
echo     set KAFKA_BOOTSTRAP_SERVERS=localhost:29092
echo     set KAFKA_TOPIC=btc-ticks
echo     set KAFKA_CONSUMER_GROUP=processing-group
echo     set DATABASE_URL=postgresql://kokops:kokops_dev@localhost:5433/kokops
echo     set HOST=0.0.0.0
echo     set PORT=8003
echo     set SERVICE_NAME=processing-service
echo     uvicorn main:app --host 0.0.0.0 --port 8003 --reload
echo.
echo   Terminal 3 (Inference):
echo     cd %INFERENCE_DIR%
echo     python -m venv .venv ^&^& .venv\Scripts\activate ^&^& pip install -q -r requirements.txt
echo     set DATABASE_URL=postgresql://kokops:kokops_dev@localhost:5433/kokops
echo     set HOST=0.0.0.0
echo     set PORT=8001
echo     set SERVICE_NAME=inference-service
echo     uvicorn main:app --host 0.0.0.0 --port 8001 --reload
echo.

endlocal
