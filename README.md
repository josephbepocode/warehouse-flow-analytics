# Warehouse Flow Analytics

A Warehouse Operations & Inventory Analytics Dashboard and CLI reporting tool built with Python and vanilla HTML/CSS/JavaScript.

> **Sample Data Notice:** All records in `data/sample_warehouse_logs.csv` are simulated sample data created for portfolio demonstration.

## Features
- **CSV Movement Ingestion:** Parses inbound/outbound receiving, shipping, and inventory movement logs across Dry, Chilled, and Frozen zones.
- **SKU Turnover & Stock Velocity:** Computes units shipped, average on-hand balance, and turnover ratio per SKU.
- **Pallet & Dock Utilization:** Measures appointments, pallet volume, average turnaround minutes, and capacity utilization per dock door.
- **Pick-Pack Throughput:** Calculates units/hour and pallets/hour by shift alongside overall inventory accuracy.
- **Cold-Chain & Expiry Risk Alerts:** Flags temperature excursions in Chilled/Frozen zones, count discrepancies, and short-dated lots expiring within 14 days.
- **Executive KPI Export:** Generates downloadable JSON and CSV executive summary reports via web UI or CLI.

## Quick Start
```bash
# Run web dashboard
python3 server.py
# Open http://127.0.0.1:8082 in your browser

# Or export executive KPI reports via CLI
python3 analytics_engine.py --export-dir ./reports
```

## Run Automated Tests
```bash
python3 -m unittest discover -s tests -v
```
