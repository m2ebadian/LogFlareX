from datetime import UTC, datetime

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator

LOG_LEVELS = ["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]


def normalize_level(value):
    """Accepts any casing (and WARN as an alias) and returns the canonical level name."""
    if value is None:
        return None
    level = value.strip().upper()
    if level == "WARN":
        level = "WARNING"
    if level not in LOG_LEVELS:
        raise ValueError(f"level must be one of {', '.join(LOG_LEVELS)}")
    return level


def as_utc(value):
    # SQLite hands datetimes back without tzinfo even though we store UTC.
    if value is not None and value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value


# ---------- logs ----------


class LogCreate(BaseModel):
    level: str
    message: str = Field(min_length=1, max_length=10_000)
    source: str = Field(min_length=1, max_length=100)
    timestamp: datetime | None = None
    context: dict | None = None

    _check_level = field_validator("level")(normalize_level)
    _utc = field_validator("timestamp")(as_utc)

    @field_validator("source")
    @classmethod
    def strip_source(cls, value):
        value = value.strip()
        if not value:
            raise ValueError("source can't be blank")
        return value


class LogBatch(BaseModel):
    logs: list[LogCreate] = Field(min_length=1, max_length=1000)


class LogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    timestamp: datetime
    level: str
    message: str
    source: str
    context: dict | None = None

    _utc = field_validator("timestamp")(as_utc)


class LogPage(BaseModel):
    items: list[LogOut]
    total: int
    limit: int
    offset: int


class BatchResult(BaseModel):
    inserted: int


class SourceCount(BaseModel):
    source: str
    count: int


# ---------- alerts ----------


class AlertRuleIn(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    level: str | None = None
    source: str | None = Field(default=None, max_length=100)
    threshold: int = Field(ge=1)
    window_minutes: int = Field(default=5, ge=1, le=1440)
    cooldown_minutes: int = Field(default=10, ge=0, le=1440)
    webhook_url: HttpUrl | None = None
    enabled: bool = True

    _check_level = field_validator("level")(normalize_level)

    @field_validator("level", "source", mode="before")
    @classmethod
    def blank_means_any(cls, value):
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @field_validator("source")
    @classmethod
    def strip_source(cls, value):
        return value.strip() if value else value


class AlertRuleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    level: str | None
    source: str | None
    threshold: int
    window_minutes: int
    cooldown_minutes: int
    webhook_url: str | None
    enabled: bool
    created_at: datetime
    last_triggered_at: datetime | None
    current_count: int = 0
    firing: bool = False

    _utc = field_validator("created_at", "last_triggered_at")(as_utc)


class AlertEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    rule_id: int
    rule_name: str
    triggered_at: datetime
    count: int
    message: str
    webhook_status: str | None

    _utc = field_validator("triggered_at")(as_utc)


# ---------- stats ----------


class TimelinePoint(BaseModel):
    time: datetime
    counts: dict[str, int]


class Stats(BaseModel):
    hours: int
    total: int
    error_rate: float
    by_level: dict[str, int]
    source_count: int
    top_sources: list[SourceCount]
    timeline: list[TimelinePoint]
    bucket_minutes: int
    active_alerts: int
