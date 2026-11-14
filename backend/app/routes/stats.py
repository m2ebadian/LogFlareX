from datetime import UTC, datetime, timedelta

from fastapi import APIRouter, Depends, Query
from sqlalchemy import Integer, cast, extract, func, select
from sqlalchemy.orm import Session

from ..alerting import current_count
from ..database import get_db
from ..models import AlertRule, Log
from ..schemas import LOG_LEVELS, Stats

router = APIRouter(tags=["stats"])

BUCKET_SIZES = [1, 5, 15, 30, 60, 180, 360]  # minutes
MAX_BUCKETS = 72


def pick_bucket_minutes(hours):
    for size in BUCKET_SIZES:
        if hours * 60 / size <= MAX_BUCKETS:
            return size
    return BUCKET_SIZES[-1]


def bucket_expression(db, seconds):
    """Groups timestamps into fixed-size buckets. SQLite and Postgres need different SQL for this."""
    if db.get_bind().dialect.name == "sqlite":
        epoch = cast(func.strftime("%s", Log.timestamp), Integer)
        return epoch / seconds
    return cast(func.floor(extract("epoch", Log.timestamp) / seconds), Integer)


@router.get("/stats", response_model=Stats)
def get_stats(hours: int = Query(24, ge=1, le=24 * 30), db: Session = Depends(get_db)):
    now = datetime.now(UTC)
    since = now - timedelta(hours=hours)
    in_window = Log.timestamp >= since

    level_rows = db.execute(select(Log.level, func.count(Log.id)).where(in_window).group_by(Log.level)).all()
    by_level = {level: 0 for level in LOG_LEVELS}
    for level, count in level_rows:
        by_level[level] = count
    total = sum(by_level.values())
    errors = by_level["ERROR"] + by_level["CRITICAL"]

    source_count = db.scalar(select(func.count(func.distinct(Log.source))).where(in_window))
    source_rows = db.execute(
        select(Log.source, func.count(Log.id))
        .where(in_window)
        .group_by(Log.source)
        .order_by(func.count(Log.id).desc())
        .limit(8)
    ).all()

    bucket_minutes = pick_bucket_minutes(hours)
    seconds = bucket_minutes * 60
    bucket = bucket_expression(db, seconds).label("bucket")
    timeline_rows = db.execute(
        select(bucket, Log.level, func.count(Log.id)).where(in_window).group_by(bucket, Log.level)
    ).all()

    counts_by_bucket = {}
    for bucket_id, level, count in timeline_rows:
        counts_by_bucket.setdefault(int(bucket_id), {})[level] = count

    # Fill in empty buckets so the chart doesn't skip over quiet periods.
    timeline = []
    first = int(since.timestamp()) // seconds
    last = int(now.timestamp()) // seconds
    for bucket_id in range(first, last + 1):
        counts = {level: 0 for level in LOG_LEVELS}
        counts.update(counts_by_bucket.get(bucket_id, {}))
        timeline.append(
            {
                "time": datetime.fromtimestamp(bucket_id * seconds, tz=UTC),
                "counts": counts,
            }
        )

    rules = db.scalars(select(AlertRule).where(AlertRule.enabled.is_(True))).all()
    active_alerts = sum(1 for rule in rules if current_count(db, rule, now) >= rule.threshold)

    return {
        "hours": hours,
        "total": total,
        "error_rate": round(errors / total, 4) if total else 0.0,
        "by_level": by_level,
        "source_count": source_count,
        "top_sources": [{"source": s, "count": c} for s, c in source_rows],
        "timeline": timeline,
        "bucket_minutes": bucket_minutes,
        "active_alerts": active_alerts,
    }
