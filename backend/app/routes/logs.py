import csv
import io
import json
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..auth import require_api_key
from ..database import get_db
from ..metrics import logs_ingested
from ..models import Log
from ..schemas import BatchResult, LogBatch, LogCreate, LogOut, LogPage, SourceCount, normalize_level

router = APIRouter(tags=["logs"])

EXPORT_LIMIT = 10_000


def parse_levels(level):
    """Turns "error,critical" into ["ERROR", "CRITICAL"]."""
    if not level:
        return []
    try:
        return [normalize_level(part) for part in level.split(",") if part.strip()]
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


def apply_filters(query, levels, source, q, start, end):
    if levels:
        query = query.where(Log.level.in_(levels))
    if source:
        query = query.where(Log.source == source)
    if q:
        # Escape LIKE wildcards so searching for "100%" matches literally.
        escaped = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        query = query.where(Log.message.ilike(f"%{escaped}%", escape="\\"))
    if start:
        query = query.where(Log.timestamp >= start)
    if end:
        query = query.where(Log.timestamp <= end)
    return query


class LogFilters:
    """Query params shared by the list and export endpoints."""

    def __init__(
        self,
        level: str | None = Query(None, description="Comma separated, e.g. ERROR,CRITICAL"),
        source: str | None = Query(None),
        q: str | None = Query(None, max_length=200, description="Case-insensitive text search"),
        start: datetime | None = Query(None),
        end: datetime | None = Query(None),
    ):
        self.levels = parse_levels(level)
        self.source = source
        self.q = q
        self.start = start
        self.end = end

    def apply(self, query):
        return apply_filters(query, self.levels, self.source, self.q, self.start, self.end)


def to_model(entry: LogCreate):
    return Log(
        level=entry.level,
        message=entry.message,
        source=entry.source,
        timestamp=entry.timestamp or datetime.now(UTC),
        context=entry.context,
    )


@router.post(
    "/logs",
    response_model=LogOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_api_key)],
)
def create_log(entry: LogCreate, db: Session = Depends(get_db)):
    log = to_model(entry)
    db.add(log)
    db.commit()
    db.refresh(log)
    logs_ingested.labels(level=log.level).inc()
    return log


@router.post(
    "/logs/batch",
    response_model=BatchResult,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_api_key)],
)
def create_logs_batch(batch: LogBatch, db: Session = Depends(get_db)):
    db.add_all([to_model(entry) for entry in batch.logs])
    db.commit()
    for entry in batch.logs:
        logs_ingested.labels(level=entry.level).inc()
    return {"inserted": len(batch.logs)}


@router.get("/logs", response_model=LogPage)
def list_logs(
    filters: LogFilters = Depends(),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    total = db.scalar(filters.apply(select(func.count(Log.id))))
    query = filters.apply(select(Log)).order_by(Log.timestamp.desc(), Log.id.desc())
    items = db.scalars(query.limit(limit).offset(offset)).all()
    return {"items": items, "total": total, "limit": limit, "offset": offset}


@router.get("/logs/export")
def export_logs(filters: LogFilters = Depends(), db: Session = Depends(get_db)):
    query = filters.apply(select(Log)).order_by(Log.timestamp.desc()).limit(EXPORT_LIMIT)

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["id", "timestamp", "level", "source", "message", "context"])
    for log in db.scalars(query):
        context = json.dumps(log.context) if log.context else ""
        writer.writerow([log.id, log.timestamp.isoformat(), log.level, log.source, log.message, context])

    return Response(
        content=buffer.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="logflarex-logs.csv"'},
    )


@router.get("/logs/{log_id}", response_model=LogOut)
def get_log(log_id: int, db: Session = Depends(get_db)):
    log = db.get(Log, log_id)
    if log is None:
        raise HTTPException(status_code=404, detail="Log not found")
    return log


@router.get("/sources", response_model=list[SourceCount])
def list_sources(db: Session = Depends(get_db)):
    rows = db.execute(
        select(Log.source, func.count(Log.id).label("count"))
        .group_by(Log.source)
        .order_by(func.count(Log.id).desc())
    ).all()
    return [{"source": source, "count": count} for source, count in rows]
