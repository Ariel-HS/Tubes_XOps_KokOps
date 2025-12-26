-- Create MLflow database for model tracking
CREATE DATABASE mlflow;

-- OHLC Candles Table
CREATE TABLE IF NOT EXISTS ohlc_candles (
    id SERIAL PRIMARY KEY,
    product_id VARCHAR(20) NOT NULL,
    timestamp TIMESTAMPTZ NOT NULL,
    interval VARCHAR(10) NOT NULL DEFAULT '1m',
    open DECIMAL(20, 8) NOT NULL,
    high DECIMAL(20, 8) NOT NULL,
    low DECIMAL(20, 8) NOT NULL,
    close DECIMAL(20, 8) NOT NULL,
    volume DECIMAL(20, 8) NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(product_id, timestamp, interval)
);

CREATE INDEX IF NOT EXISTS idx_ohlc_product_time 
    ON ohlc_candles(product_id, timestamp DESC);

-- Predictions Table
CREATE TABLE IF NOT EXISTS predictions (
    id SERIAL PRIMARY KEY,
    product_id VARCHAR(20) NOT NULL,
    timestamp TIMESTAMPTZ NOT NULL,
    signal VARCHAR(10) NOT NULL CHECK (signal IN ('BUY', 'SELL', 'HOLD')),
    confidence DECIMAL(5, 4) NOT NULL,
    price DECIMAL(20, 8) NOT NULL,
    sma_short DECIMAL(20, 8),
    sma_long DECIMAL(20, 8),
    model_version VARCHAR(50),
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_predictions_product_time 
    ON predictions(product_id, timestamp DESC);

-- Raw Ticks Table
CREATE TABLE IF NOT EXISTS raw_ticks (
    id SERIAL PRIMARY KEY,
    product_id VARCHAR(20) NOT NULL,
    price DECIMAL(20, 8) NOT NULL,
    volume_24h DECIMAL(20, 8),
    best_bid DECIMAL(20, 8),
    best_ask DECIMAL(20, 8),
    side VARCHAR(10),
    timestamp TIMESTAMPTZ NOT NULL,
    sequence BIGINT,
    created_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_raw_ticks_product_time 
    ON raw_ticks(product_id, timestamp DESC);
