-- OHLC candles table for storing aggregated candlestick data
CREATE TABLE IF NOT EXISTS ohlc_candles (
    id SERIAL PRIMARY KEY,
    product_id VARCHAR(20) NOT NULL,    
    timestamp TIMESTAMPTZ NOT NULL,
    interval VARCHAR(10) NOT NULL,     
    open DECIMAL(18,8) NOT NULL,
    high DECIMAL(18,8) NOT NULL,
    low DECIMAL(18,8) NOT NULL,
    close DECIMAL(18,8) NOT NULL,
    volume DECIMAL(18,8) NOT NULL DEFAULT 0,
    trade_count INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(product_id, timestamp, interval)
);

-- Create index for ohlc table
CREATE INDEX IF NOT EXISTS idx_ohlc_symbol_timestamp ON ohlc_candles(symbol, timestamp DESC);

-- Raw ticks table for storing original tick data 
CREATE TABLE IF NOT EXISTS raw_ticks (
    id SERIAL PRIMARY KEY,
    product_id VARCHAR(20) NOT NULL,   
    price DECIMAL(18,8) NOT NULL,
    volume_24h DECIMAL(18,8),          
    best_bid DECIMAL(18,8),
    best_ask DECIMAL(18,8),
    side VARCHAR(10),
    sequence BIGINT,                   
    timestamp TIMESTAMPTZ NOT NULL,
    received_at TIMESTAMPTZ DEFAULT NOW()
);

-- Create index for raw ticks
CREATE INDEX IF NOT EXISTS idx_raw_ticks_symbol_timestamp ON raw_ticks(symbol, timestamp DESC);