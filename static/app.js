async function init() {
  const res = await fetch("/api/analytics");
  const d = await res.json();
  const k = d.kpis;
  const cards = [
    ["Total Pallets", k.total_pallets],
    ["Inbound / Outbound", k.inbound_pallets + " / " + k.outbound_pallets],
    ["Units Processed", k.total_units.toLocaleString()],
    ["Throughput (Units/Hr)", k.overall_units_per_hour],
    ["Inventory Accuracy", k.inventory_accuracy_pct + "%"],
    ["Risk Alerts", k.active_risk_alerts],
  ];
  document.getElementById("kpis").innerHTML = cards.map(function(pair) {
    return "<div class=\"kpi\"><div class=\"label\">" + pair[0] + "</div><div class=\"val\">" + pair[1] + "</div></div>";
  }).join("");
  document.getElementById("dock-bars").innerHTML = d.dock_utilization.map(function(x) {
    return "<div class=\"bar-row\"><div><strong>" + x.dock_door + "</strong> - " + x.utilization_pct + "% (" + x.pallets + " pallets, avg " + x.avg_turn_mins + " min)</div><div class=\"bar-track\"><div class=\"bar-fill\" style=\"width:" + x.utilization_pct + "%\"></div></div></div>";
  }).join("");
  document.getElementById("shift-body").innerHTML = d.throughput_by_shift.map(function(s) {
    return "<tr><td>" + s.shift + "</td><td>" + s.movements + "</td><td>" + s.units + "</td><td>" + s.units_per_hour + "</td><td>" + s.pallets_per_hour + "</td></tr>";
  }).join("");
  document.getElementById("alerts-body").innerHTML = d.risk_alerts.map(function(a) {
    return "<tr><td><span class=\"pill " + a.severity + "\">" + a.severity + "</span></td><td><strong>" + a.sku + "</strong></td><td>" + a.product_name + "</td><td>" + a.zone + "</td><td>" + a.reasons + "</td></tr>";
  }).join("");
  document.getElementById("sku-body").innerHTML = d.sku_turnover.map(function(s) {
    return "<tr><td><strong>" + s.sku + "</strong></td><td>" + s.product_name + "</td><td>" + s.zone + "</td><td>" + s.units_shipped + "</td><td>" + s.avg_on_hand + "</td><td>" + s.turnover_ratio + "x</td></tr>";
  }).join("");
}
init();
