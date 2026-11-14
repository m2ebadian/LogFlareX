from prometheus_client import Counter

logs_ingested = Counter(
    "logflarex_logs_ingested_total",
    "Number of log entries ingested",
    ["level"],
)

alerts_triggered = Counter(
    "logflarex_alerts_triggered_total",
    "Number of times an alert rule fired",
)
