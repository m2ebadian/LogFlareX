import logging
from datetime import UTC, datetime, timedelta

import httpx
from sqlalchemy import delete, func, select

from .metrics import alerts_triggered
from .models import AlertEvent, AlertRule, Log

logger = logging.getLogger(__name__)


def _utc(value):
    if value is not None and value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value


def count_matching_logs(db, since, level=None, source=None):
    query = select(func.count(Log.id)).where(Log.timestamp >= since)
    if level:
        query = query.where(Log.level == level)
    if source:
        query = query.where(Log.source == source)
    return db.scalar(query)


def current_count(db, rule, now=None):
    now = now or datetime.now(UTC)
    since = now - timedelta(minutes=rule.window_minutes)
    return count_matching_logs(db, since, rule.level, rule.source)


def describe(rule, count):
    what = f"{rule.level} logs" if rule.level else "logs"
    where = f"from {rule.source}" if rule.source else "across all sources"
    return (
        f"{rule.name}: {count} {what} {where} in the last {rule.window_minutes} min "
        f"(threshold {rule.threshold})"
    )


def send_webhook(url, rule, event):
    message = f"[LogFlareX] {event.message}"
    payload = {
        # "text" is what Slack expects and "content" is what Discord expects,
        # so the same rule works with either one without extra config.
        "text": message,
        "content": message,
        "rule": rule.name,
        "count": event.count,
        "threshold": rule.threshold,
        "window_minutes": rule.window_minutes,
        "triggered_at": event.triggered_at.isoformat(),
    }
    try:
        response = httpx.post(url, json=payload, timeout=5)
        return f"HTTP {response.status_code}"
    except httpx.HTTPError as exc:
        logger.warning("Webhook for rule %s failed: %s", rule.id, exc)
        return "failed"


def evaluate_rules(db, now=None):
    """Checks every enabled rule and records an event for each one that fires.

    A rule that already fired stays quiet until its cooldown has passed, so a
    sustained error spike doesn't spam the webhook every check interval.
    """
    now = now or datetime.now(UTC)
    fired = []

    rules = db.scalars(select(AlertRule).where(AlertRule.enabled.is_(True))).all()
    for rule in rules:
        count = current_count(db, rule, now)
        if count < rule.threshold:
            continue

        last = _utc(rule.last_triggered_at)
        if last and now - last < timedelta(minutes=rule.cooldown_minutes):
            continue

        event = AlertEvent(rule_id=rule.id, triggered_at=now, count=count, message=describe(rule, count))
        if rule.webhook_url:
            event.webhook_status = send_webhook(rule.webhook_url, rule, event)

        rule.last_triggered_at = now
        db.add(event)
        alerts_triggered.inc()
        fired.append(event)
        logger.info("Alert fired: %s", event.message)

    db.commit()
    return fired


def delete_old_logs(db, days, now=None):
    if days <= 0:
        return 0
    now = now or datetime.now(UTC)
    cutoff = now - timedelta(days=days)
    result = db.execute(delete(Log).where(Log.timestamp < cutoff))
    db.commit()
    return result.rowcount
