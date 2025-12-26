#!/bin/bash
# =============================================================================
# Superset Auto-Setup Script
# Auto-creates: Database Connection, Datasets, Charts, and Dashboard
# =============================================================================

echo "================================================"
echo "Superset Auto-Setup Starting..."
echo "================================================"

# Wait for Superset health endpoint
echo "Waiting for Superset health endpoint..."
for i in $(seq 1 60); do
    if curl -s "http://localhost:8088/health" > /dev/null 2>&1; then
        echo "Superset is ready!"
        break
    fi
    echo "  Waiting... ($i/60)"
    sleep 2
done

# Create Python setup script
cat > /tmp/setup_superset.py << 'PYEOF'
#!/usr/bin/env python3
"""
KokOps Superset Auto-Setup
Creates: Database, Datasets, Charts, and Dashboard
"""
import os
import json
import logging

logging.basicConfig(level=logging.INFO, format='%(message)s')
log = logging.getLogger()

# Config from environment
PG_HOST = os.environ.get("POSTGRES_HOST", "postgres")
PG_PORT = os.environ.get("POSTGRES_PORT", "5432")
PG_USER = os.environ.get("POSTGRES_USER", "kokops")
PG_PASS = os.environ.get("POSTGRES_PASSWORD", "kokops_dev")
PG_DB = os.environ.get("POSTGRES_DB", "kokops")

DATABASE_NAME = "KokOps PostgreSQL"
SQLALCHEMY_URI = f"postgresql://{PG_USER}:{PG_PASS}@{PG_HOST}:{PG_PORT}/{PG_DB}"
TABLES = ["ohlc_candles", "predictions", "raw_ticks"]


def setup_database_and_datasets(app):
    """Create database connection and datasets"""
    from superset.extensions import db
    from superset.models.core import Database
    from superset.connectors.sqla.models import SqlaTable
    
    datasets = {}
    
    # Setup database connection
    database = db.session.query(Database).filter_by(database_name=DATABASE_NAME).first()
    if database:
        log.info(f"✓ Database '{DATABASE_NAME}' exists (id={database.id})")
    else:
        database = Database(
            database_name=DATABASE_NAME,
            sqlalchemy_uri=SQLALCHEMY_URI,
            expose_in_sqllab=True,
            allow_run_async=True,
            allow_ctas=False,
            allow_cvas=False,
            allow_dml=False,
        )
        db.session.add(database)
        db.session.commit()
        log.info(f"✓ Created database: {DATABASE_NAME} (id={database.id})")
    
    # Setup datasets
    for table_name in TABLES:
        dataset = db.session.query(SqlaTable).filter_by(
            table_name=table_name,
            database_id=database.id
        ).first()
        
        if dataset:
            log.info(f"✓ Dataset '{table_name}' exists (id={dataset.id})")
            datasets[table_name] = dataset
            continue
        
        try:
            dataset = SqlaTable(
                table_name=table_name,
                database_id=database.id,
                schema="public",
            )
            db.session.add(dataset)
            db.session.commit()
            
            try:
                dataset.fetch_metadata()
                db.session.commit()
            except:
                pass
            
            log.info(f"✓ Created dataset: {table_name} (id={dataset.id})")
            datasets[table_name] = dataset
        except Exception as e:
            log.error(f"✗ Error creating {table_name}: {e}")
    
    return database, datasets


def setup_charts(app, datasets):
    """Create charts for visualization"""
    from superset.extensions import db
    from superset.models.slice import Slice
    from superset.connectors.sqla.models import SqlaTable
    
    charts = []
    
    # =========================================================================
    # Chart 1: BTC Price Line Chart (from ohlc_candles)
    # =========================================================================
    ohlc_ds = datasets.get("ohlc_candles")
    if ohlc_ds:
        chart_name = "BTC-USD Price"
        existing = db.session.query(Slice).filter_by(slice_name=chart_name).first()
        if existing:
            log.info(f"✓ Chart '{chart_name}' exists (id={existing.id})")
            charts.append(existing)
        else:
            params = {
                "datasource": f"{ohlc_ds.id}__table",
                "viz_type": "echarts_timeseries_line",
                "x_axis": "timestamp",
                "time_grain_sqla": "PT1M",
                "metrics": [{
                    "expressionType": "SIMPLE",
                    "column": {"column_name": "close", "type": "DECIMAL"},
                    "aggregate": "AVG",
                    "label": "Close Price"
                }],
                "groupby": [],
                "row_limit": 500,
                "order_desc": True,
                "truncate_metric": True,
                "show_legend": True,
                "rich_tooltip": True,
                "tooltipTimeFormat": "%Y-%m-%d %H:%M",
                "x_axis_time_format": "%H:%M",
                "y_axis_format": "$,.2f",
                "color_scheme": "supersetColors",
                "seriesType": "line",
                "show_value": False,
                "stack": False,
                "area": False,
                "markerEnabled": False,
                "markerSize": 6,
                "zoomable": True,
            }
            chart = Slice(
                slice_name=chart_name,
                datasource_id=ohlc_ds.id,
                datasource_type="table",
                viz_type="echarts_timeseries_line",
                params=json.dumps(params),
                description="Real-time BTC-USD price from OHLC candles",
            )
            db.session.add(chart)
            db.session.commit()
            log.info(f"✓ Created chart: {chart_name} (id={chart.id})")
            charts.append(chart)
    
    # =========================================================================
    # Chart 2: Signal Distribution Pie Chart (from predictions)
    # =========================================================================
    pred_ds = datasets.get("predictions")
    if pred_ds:
        chart_name = "Signal Distribution"
        existing = db.session.query(Slice).filter_by(slice_name=chart_name).first()
        if existing:
            log.info(f"✓ Chart '{chart_name}' exists (id={existing.id})")
            charts.append(existing)
        else:
            params = {
                "datasource": f"{pred_ds.id}__table",
                "viz_type": "pie",
                "groupby": ["signal"],
                "metric": {
                    "expressionType": "SQL",
                    "sqlExpression": "COUNT(*)",
                    "label": "Count"
                },
                "row_limit": 100,
                "color_scheme": "supersetColors",
                "show_legend": True,
                "show_labels": True,
                "labels_outside": True,
                "label_type": "key_value_percent",
                "number_format": "SMART_NUMBER",
                "date_format": "smart_date",
                "innerRadius": 30,
                "outerRadius": 70,
            }
            chart = Slice(
                slice_name=chart_name,
                datasource_id=pred_ds.id,
                datasource_type="table",
                viz_type="pie",
                params=json.dumps(params),
                description="Distribution of BUY/SELL/HOLD signals",
            )
            db.session.add(chart)
            db.session.commit()
            log.info(f"✓ Created chart: {chart_name} (id={chart.id})")
            charts.append(chart)
    
    # =========================================================================
    # Chart 3: OHLC Candlestick Chart
    # =========================================================================
    if ohlc_ds:
        chart_name = "OHLC Candlestick"
        existing = db.session.query(Slice).filter_by(slice_name=chart_name).first()
        if existing:
            log.info(f"✓ Chart '{chart_name}' exists (id={existing.id})")
            charts.append(existing)
        else:
            params = {
                "datasource": f"{ohlc_ds.id}__table",
                "viz_type": "echarts_timeseries_bar",
                "x_axis": "timestamp",
                "time_grain_sqla": "PT1M",
                "metrics": [
                    {"expressionType": "SIMPLE", "column": {"column_name": "open", "type": "DECIMAL"}, "aggregate": "AVG", "label": "Open"},
                    {"expressionType": "SIMPLE", "column": {"column_name": "high", "type": "DECIMAL"}, "aggregate": "MAX", "label": "High"},
                    {"expressionType": "SIMPLE", "column": {"column_name": "low", "type": "DECIMAL"}, "aggregate": "MIN", "label": "Low"},
                    {"expressionType": "SIMPLE", "column": {"column_name": "close", "type": "DECIMAL"}, "aggregate": "AVG", "label": "Close"},
                ],
                "groupby": [],
                "row_limit": 200,
                "order_desc": True,
                "show_legend": True,
                "rich_tooltip": True,
                "y_axis_format": "$,.2f",
                "color_scheme": "supersetColors",
                "seriesType": "bar",
                "stack": False,
                "zoomable": True,
            }
            chart = Slice(
                slice_name=chart_name,
                datasource_id=ohlc_ds.id,
                datasource_type="table",
                viz_type="echarts_timeseries_bar",
                params=json.dumps(params),
                description="OHLC candlestick price chart",
            )
            db.session.add(chart)
            db.session.commit()
            log.info(f"✓ Created chart: {chart_name} (id={chart.id})")
            charts.append(chart)
    
    # =========================================================================
    # Chart 4: Confidence Over Time
    # =========================================================================
    if pred_ds:
        chart_name = "Prediction Confidence"
        existing = db.session.query(Slice).filter_by(slice_name=chart_name).first()
        if existing:
            log.info(f"✓ Chart '{chart_name}' exists (id={existing.id})")
            charts.append(existing)
        else:
            params = {
                "datasource": f"{pred_ds.id}__table",
                "viz_type": "echarts_timeseries_line",
                "x_axis": "timestamp",
                "time_grain_sqla": "PT1M",
                "metrics": [{
                    "expressionType": "SIMPLE",
                    "column": {"column_name": "confidence", "type": "DECIMAL"},
                    "aggregate": "AVG",
                    "label": "Confidence"
                }],
                "groupby": ["signal"],
                "row_limit": 200,
                "order_desc": True,
                "show_legend": True,
                "rich_tooltip": True,
                "y_axis_format": ",.1%",
                "color_scheme": "supersetColors",
                "seriesType": "line",
                "markerEnabled": True,
                "markerSize": 6,
                "zoomable": True,
            }
            chart = Slice(
                slice_name=chart_name,
                datasource_id=pred_ds.id,
                datasource_type="table",
                viz_type="echarts_timeseries_line",
                params=json.dumps(params),
                description="Prediction confidence over time by signal type",
            )
            db.session.add(chart)
            db.session.commit()
            log.info(f"✓ Created chart: {chart_name} (id={chart.id})")
            charts.append(chart)
    
    # =========================================================================
    # Chart 5: OHLC Volume Bar Chart
    # =========================================================================
    if ohlc_ds:
        chart_name = "Trading Volume"
        existing = db.session.query(Slice).filter_by(slice_name=chart_name).first()
        if existing:
            log.info(f"✓ Chart '{chart_name}' exists (id={existing.id})")
            charts.append(existing)
        else:
            params = {
                "datasource": f"{ohlc_ds.id}__table",
                "viz_type": "echarts_timeseries_bar",
                "x_axis": "timestamp",
                "time_grain_sqla": "PT1M",
                "metrics": [{
                    "expressionType": "SIMPLE",
                    "column": {"column_name": "volume", "type": "DECIMAL"},
                    "aggregate": "SUM",
                    "label": "Volume"
                }],
                "groupby": [],
                "row_limit": 200,
                "order_desc": True,
                "show_legend": False,
                "rich_tooltip": True,
                "y_axis_format": "SMART_NUMBER",
                "color_scheme": "supersetColors",
                "zoomable": True,
            }
            chart = Slice(
                slice_name=chart_name,
                datasource_id=ohlc_ds.id,
                datasource_type="table",
                viz_type="echarts_timeseries_bar",
                params=json.dumps(params),
                description="Trading volume over time",
            )
            db.session.add(chart)
            db.session.commit()
            log.info(f"✓ Created chart: {chart_name} (id={chart.id})")
            charts.append(chart)
    
    # =========================================================================
    # Chart 6: Price Statistics Big Number
    # =========================================================================
    if ohlc_ds:
        chart_name = "Current Price"
        existing = db.session.query(Slice).filter_by(slice_name=chart_name).first()
        if existing:
            log.info(f"✓ Chart '{chart_name}' exists (id={existing.id})")
            charts.append(existing)
        else:
            params = {
                "datasource": f"{ohlc_ds.id}__table",
                "viz_type": "big_number_total",
                "metric": {
                    "expressionType": "SQL",
                    "sqlExpression": "MAX(close)",
                    "label": "Latest Price"
                },
                "y_axis_format": "$,.2f",
                "header_font_size": 0.4,
                "subheader_font_size": 0.15,
            }
            chart = Slice(
                slice_name=chart_name,
                datasource_id=ohlc_ds.id,
                datasource_type="table",
                viz_type="big_number_total",
                params=json.dumps(params),
                description="Current BTC-USD price",
            )
            db.session.add(chart)
            db.session.commit()
            log.info(f"✓ Created chart: {chart_name} (id={chart.id})")
            charts.append(chart)
    
    return charts


def setup_dashboard(app, charts):
    """Create main dashboard"""
    from superset.extensions import db
    from superset.models.dashboard import Dashboard
    import json
    
    dashboard_title = "KokOps Crypto Dashboard"
    
    existing = db.session.query(Dashboard).filter_by(dashboard_title=dashboard_title).first()
    if existing:
        log.info(f"✓ Dashboard '{dashboard_title}' exists (id={existing.id})")
        return existing
    
    # Create position JSON for dashboard layout
    # 12 column grid, each row is 8 units tall
    positions = {
        "DASHBOARD_VERSION_KEY": "v2",
        "ROOT_ID": {"type": "ROOT", "id": "ROOT_ID", "children": ["GRID_ID"]},
        "GRID_ID": {
            "type": "GRID",
            "id": "GRID_ID", 
            "children": ["ROW-1", "ROW-2", "ROW-3"],
            "parents": ["ROOT_ID"]
        },
        "HEADER_ID": {
            "type": "HEADER",
            "id": "HEADER_ID",
            "meta": {"text": "KokOps Crypto Dashboard"}
        },
    }
    
    # Row 1: Current Price (3 cols) + BTC Price Chart (9 cols) - TALL
    positions["ROW-1"] = {
        "type": "ROW",
        "id": "ROW-1",
        "children": [],
        "parents": ["GRID_ID"],
        "meta": {"background": "BACKGROUND_TRANSPARENT"}
    }
    
    # Row 2: OHLC Candlestick (full width) - TALL
    positions["ROW-2"] = {
        "type": "ROW",
        "id": "ROW-2", 
        "children": [],
        "parents": ["GRID_ID"],
        "meta": {"background": "BACKGROUND_TRANSPARENT"}
    }
    
    # Row 3: Signal Pie (4 cols) + Volume (4 cols) + Confidence (4 cols)
    positions["ROW-3"] = {
        "type": "ROW",
        "id": "ROW-3",
        "children": [],
        "parents": ["GRID_ID"],
        "meta": {"background": "BACKGROUND_TRANSPARENT"}
    }
    
    # Add charts to positions (name, row, width, height)
    # Height: 70+ for main charts, 55 for bottom row - taller = better aspect ratio
    chart_configs = [
        ("Current Price", "ROW-1", 3, 70),
        ("BTC-USD Price", "ROW-1", 9, 70),
        ("OHLC Candlestick", "ROW-2", 12, 70),
        ("Signal Distribution", "ROW-3", 4, 55),
        ("Trading Volume", "ROW-3", 4, 55),
        ("Prediction Confidence", "ROW-3", 4, 55),
    ]
    
    chart_map = {c.slice_name: c for c in charts}
    
    for chart_name, row_id, width, height in chart_configs:
        chart = chart_map.get(chart_name)
        if not chart:
            continue
        
        chart_id = f"CHART-{chart.id}"
        positions[chart_id] = {
            "type": "CHART",
            "id": chart_id,
            "children": [],
            "parents": ["ROOT_ID", "GRID_ID", row_id],
            "meta": {
                "width": width,
                "height": height,
                "chartId": chart.id,
                "sliceName": chart.slice_name
            }
        }
        positions[row_id]["children"].append(chart_id)
    
    dashboard = Dashboard(
        dashboard_title=dashboard_title,
        slug="kokops-crypto",
        position_json=json.dumps(positions),
        published=True,
    )
    dashboard.slices = charts
    db.session.add(dashboard)
    db.session.commit()
    log.info(f"✓ Created dashboard: {dashboard_title} (id={dashboard.id})")
    return dashboard


def main():
    log.info("")
    log.info("=" * 50)
    log.info("KokOps Superset Auto-Setup")
    log.info("=" * 50)
    
    from superset.app import create_app
    app = create_app()
    
    with app.app_context():
        log.info("")
        log.info("[1/3] Setting up Database & Datasets...")
        log.info("-" * 40)
        database, datasets = setup_database_and_datasets(app)
        
        log.info("")
        log.info("[2/3] Creating Charts...")
        log.info("-" * 40)
        charts = setup_charts(app, datasets)
        
        log.info("")
        log.info("[3/3] Creating Dashboard...")
        log.info("-" * 40)
        dashboard = setup_dashboard(app, charts)
    
    log.info("")
    log.info("=" * 50)
    log.info("Setup Complete!")
    log.info("=" * 50)
    log.info("")


if __name__ == "__main__":
    main()
PYEOF

# Run the setup script
echo ""
cd /app && python /tmp/setup_superset.py

echo ""
echo "================================================"
echo "Superset Auto-Setup Complete!"
echo "================================================"
echo ""
echo "Access Superset: http://localhost:8088"
echo "Dashboard: http://localhost:8088/superset/dashboard/kokops-crypto/"
echo "Login: admin / admin"
echo ""
