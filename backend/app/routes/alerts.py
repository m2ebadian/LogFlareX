from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from ..alerting import current_count, evaluate_rules
from ..database import get_db
from ..models import AlertEvent, AlertRule
from ..schemas import AlertEventOut, AlertRuleIn, AlertRuleOut

router = APIRouter(prefix="/alerts", tags=["alerts"])


def rule_out(db, rule):
    out = AlertRuleOut.model_validate(rule)
    out.current_count = current_count(db, rule)
    out.firing = rule.enabled and out.current_count >= rule.threshold
    return out


def event_out(event):
    return AlertEventOut(
        id=event.id,
        rule_id=event.rule_id,
        rule_name=event.rule.name,
        triggered_at=event.triggered_at,
        count=event.count,
        message=event.message,
        webhook_status=event.webhook_status,
    )


def get_rule_or_404(db, rule_id):
    rule = db.get(AlertRule, rule_id)
    if rule is None:
        raise HTTPException(status_code=404, detail="Alert rule not found")
    return rule


def rule_fields(data: AlertRuleIn):
    fields = data.model_dump()
    if fields["webhook_url"] is not None:
        fields["webhook_url"] = str(fields["webhook_url"])
    return fields


@router.get("/rules", response_model=list[AlertRuleOut])
def list_rules(db: Session = Depends(get_db)):
    rules = db.scalars(select(AlertRule).order_by(AlertRule.id)).all()
    return [rule_out(db, rule) for rule in rules]


@router.post("/rules", response_model=AlertRuleOut, status_code=status.HTTP_201_CREATED)
def create_rule(data: AlertRuleIn, db: Session = Depends(get_db)):
    rule = AlertRule(**rule_fields(data))
    db.add(rule)
    db.commit()
    db.refresh(rule)
    return rule_out(db, rule)


@router.get("/rules/{rule_id}", response_model=AlertRuleOut)
def get_rule(rule_id: int, db: Session = Depends(get_db)):
    return rule_out(db, get_rule_or_404(db, rule_id))


@router.put("/rules/{rule_id}", response_model=AlertRuleOut)
def update_rule(rule_id: int, data: AlertRuleIn, db: Session = Depends(get_db)):
    rule = get_rule_or_404(db, rule_id)
    for key, value in rule_fields(data).items():
        setattr(rule, key, value)
    db.commit()
    db.refresh(rule)
    return rule_out(db, rule)


@router.delete("/rules/{rule_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_rule(rule_id: int, db: Session = Depends(get_db)):
    rule = get_rule_or_404(db, rule_id)
    db.delete(rule)
    db.commit()


@router.post("/check", response_model=list[AlertEventOut])
def run_check(db: Session = Depends(get_db)):
    """Evaluates all rules right away instead of waiting for the background worker."""
    events = evaluate_rules(db)
    return [event_out(event) for event in events]


@router.get("/events", response_model=list[AlertEventOut])
def list_events(
    rule_id: int | None = None,
    limit: int = Query(50, ge=1, le=500),
    db: Session = Depends(get_db),
):
    query = select(AlertEvent).options(joinedload(AlertEvent.rule))
    if rule_id is not None:
        query = query.where(AlertEvent.rule_id == rule_id)
    events = db.scalars(query.order_by(AlertEvent.triggered_at.desc()).limit(limit)).all()
    return [event_out(event) for event in events]
