"""Warehouse Operations & Inventory Analytics Engine (Sample Data)."""
from __future__ import annotations

import argparse
import csv
import io
import json
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path
from typing import Any


def parse_csv_text(csv_text: str) -> list[dict[str, Any]]:
    """Parse warehouse movement CSV text into typed records."""
    reader = csv.DictReader(io.StringIO(csv_text))
    records: list[dict[str, Any]] = []
    for row in reader:
        if not row.get("record_id"):
            continue
        records.append({
            "record_id": row["record_id"].strip(),
            "date": row["date"].strip(),
            "shift": row["shift"].strip(),
            "movement_type": row["movement_type"].strip(),
            "dock_door": row["dock_door"].strip(),
            "zone": row["zone"].strip(),
            "sku": row["sku"].strip(),
            "product_name": row["product_name"].strip(),
            "pallets": int(row["pallets"]),
            "units": int(row["units"]),
            "on_hand_units": int(row["on_hand_units"]),
            "pick_pack_mins": float(row["pick_pack_mins"]),
            "temp_c": float(row["temp_c"]),
            "max_temp_c": float(row["max_temp_c"]),
            "expiry_date": row["expiry_date"].strip(),
            "discrepancy_units": int(row["discrepancy_units"]),
        })
    return records


def load_csv_file(path: Path) -> list[dict[str, Any]]:
    return parse_csv_text(path.read_text(encoding="utf-8"))


def compute_analytics(
    records: list[dict[str, Any]],
    as_of_date: date | None = None,
    expiry_window_days: int = 14,
    dock_shift_capacity_pallets: int = 60,
) -> dict[str, Any]:
    """Compute SKU turnover, dock utilization, throughput, and cold-chain/expiry risk alerts."""
    ref_date = as_of_date or date(2026, 12, 24)

    total_pallets = sum(r["pallets"] for r in records)
    inbound_pallets = sum(r["pallets"] for r in records if r["movement_type"] == "Inbound")
    outbound_pallets = sum(r["pallets"] for r in records if r["movement_type"] == "Outbound")
    total_units = sum(r["units"] for r in records)
    total_discrepancy = sum(r["discrepancy_units"] for r in records)
    inventory_accuracy_pct = round(
        (1.0 - (total_discrepancy / max(1, total_units))) * 100.0, 2
    )

    sku_shipped: dict[str, int] = defaultdict(int)
    sku_on_hand: dict[str, list[int]] = defaultdict(list)
    sku_meta: dict[str, dict[str, str]] = {}
    for r in records:
        sku = r["sku"]
        sku_meta[sku] = {"product_name": r["product_name"], "zone": r["zone"]}
        sku_on_hand[sku].append(r["on_hand_units"])
        if r["movement_type"] == "Outbound":
            sku_shipped[sku] += r["units"]

    sku_turnover = []
    for sku, on_hand_list in sku_on_hand.items():
        avg_on_hand = sum(on_hand_list) / len(on_hand_list)
        shipped = sku_shipped.get(sku, 0)
        ratio = round(shipped / max(1.0, avg_on_hand), 2)
        sku_turnover.append({
            "sku": sku,
            "product_name": sku_meta[sku]["product_name"],
            "zone": sku_meta[sku]["zone"],
            "units_shipped": shipped,
            "avg_on_hand": round(avg_on_hand, 1),
            "turnover_ratio": ratio,
        })
    sku_turnover.sort(key=lambda x: x["turnover_ratio"], reverse=True)

    dock_stats: dict[str, dict[str, Any]] = {}
    for r in records:
        d = r["dock_door"]
        if d not in dock_stats:
            dock_stats[d] = {"dock_door": d, "appointments": 0, "pallets": 0, "total_mins": 0.0}
        dock_stats[d]["appointments"] += 1
        dock_stats[d]["pallets"] += r["pallets"]
        dock_stats[d]["total_mins"] += r["pick_pack_mins"]

    dock_utilization = []
    for d, st in sorted(dock_stats.items()):
        util_pct = round(min(100.0, (st["pallets"] / max(1, dock_shift_capacity_pallets)) * 100.0), 1)
        avg_turn_mins = round(st["total_mins"] / max(1, st["appointments"]), 1)
        dock_utilization.append({
            "dock_door": d,
            "appointments": st["appointments"],
            "pallets": st["pallets"],
            "avg_turn_mins": avg_turn_mins,
            "utilization_pct": util_pct,
        })

    shift_stats: dict[str, dict[str, Any]] = {}
    for r in records:
        sh = r["shift"]
        if sh not in shift_stats:
            shift_stats[sh] = {"shift": sh, "movements": 0, "units": 0, "pallets": 0, "mins": 0.0}
        shift_stats[sh]["movements"] += 1
        shift_stats[sh]["units"] += r["units"]
        shift_stats[sh]["pallets"] += r["pallets"]
        shift_stats[sh]["mins"] += r["pick_pack_mins"]

    throughput_by_shift = []
    for sh, st in shift_stats.items():
        hours = max(0.01, st["mins"] / 60.0)
        throughput_by_shift.append({
            "shift": sh,
            "movements": st["movements"],
            "units": st["units"],
            "pallets": st["pallets"],
            "units_per_hour": round(st["units"] / hours, 1),
            "pallets_per_hour": round(st["pallets"] / hours, 1),
        })

    total_hours = max(0.01, sum(r["pick_pack_mins"] for r in records) / 60.0)
    overall_units_per_hour = round(total_units / total_hours, 1)

    alerts = []
    for r in records:
        reasons = []
        severity = "Medium"
        exp = datetime.strptime(r["expiry_date"], "%Y-%m-%d").date()
        days_left = (exp - ref_date).days
        if days_left <= expiry_window_days:
            reasons.append(f"Expiring in {days_left} days ({r['expiry_date']})")
            if days_left <= 7:
                severity = "High"
        if r["zone"] in ("Chilled", "Frozen") and r["temp_c"] > r["max_temp_c"]:
            reasons.append(f"Temp excursion: {r['temp_c']}C > {r['max_temp_c']}C limit")
            severity = "Critical"
        if r["discrepancy_units"] > 0:
            reasons.append(f"Count discrepancy: {r['discrepancy_units']} units")
        if reasons:
            alerts.append({
                "record_id": r["record_id"],
                "sku": r["sku"],
                "product_name": r["product_name"],
                "zone": r["zone"],
                "severity": severity,
                "days_to_expiry": days_left,
                "reasons": "; ".join(reasons),
            })

    severity_rank = {"Critical": 0, "High": 1, "Medium": 2}
    alerts.sort(key=lambda a: (severity_rank.get(a["severity"], 3), a["days_to_expiry"]))

    return {
        "is_sample_data": True,
        "as_of_date": ref_date.isoformat(),
        "kpis": {
            "total_movements": len(records),
            "total_pallets": total_pallets,
            "inbound_pallets": inbound_pallets,
            "outbound_pallets": outbound_pallets,
            "total_units": total_units,
            "overall_units_per_hour": overall_units_per_hour,
            "inventory_accuracy_pct": inventory_accuracy_pct,
            "active_risk_alerts": len(alerts),
        },
        "sku_turnover": sku_turnover,
        "dock_utilization": dock_utilization,
        "throughput_by_shift": throughput_by_shift,
        "risk_alerts": alerts,
    }


def executive_kpi_csv(report: dict[str, Any]) -> str:
    """Serialize executive KPI summary and risk alerts to CSV format."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Section", "Metric_or_ID", "Value_or_Detail", "Notes"])
    for k, v in report["kpis"].items():
        writer.writerow(["KPI", k, v, "Sample Dataset"])
    for d in report["dock_utilization"]:
        writer.writerow([
            "Dock Utilization",
            d["dock_door"],
            f"{d['utilization_pct']}%",
            f"{d['pallets']} pallets / {d['appointments']} appts / avg {d['avg_turn_mins']} min",
        ])
    for a in report["risk_alerts"]:
        writer.writerow(["Risk Alert", f"{a['sku']} ({a['severity']})", a["reasons"], a["zone"]])
    return buf.getvalue()


def main() -> None:
    parser = argparse.ArgumentParser(description="Warehouse Flow Analytics CLI")
    parser.add_argument("--input", default=str(Path(__file__).resolve().parent / "data" / "sample_warehouse_logs.csv"))
    parser.add_argument("--export-dir", default="")
    args = parser.parse_args()

    records = load_csv_file(Path(args.input))
    report = compute_analytics(records)
    if args.export_dir:
        out_dir = Path(args.export_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        (out_dir / "executive_kpi_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        (out_dir / "executive_kpi_report.csv").write_text(executive_kpi_csv(report), encoding="utf-8")
        print(f"Exported JSON and CSV reports to {out_dir}")
    else:
        print(json.dumps(report["kpis"], indent=2))


if __name__ == "__main__":
    main()
