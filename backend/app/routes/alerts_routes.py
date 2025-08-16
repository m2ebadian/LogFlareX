from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.orm import Session
from datetime import datetime, timedelta
from typing import List
from pydantic import BaseModel, Field

from app.database import get_db  
from app.models.models import Log
from app.routes.logs_routes import LogLevelEnum  

router = APIRouter()

class AlertResponse(BaseModel):
    """
    Represents a triggered alert response.
    """
    alert: str = Field(..., description="Description of the triggered alert")
    error_count: int = Field(..., ge=0, description="Number of ERROR logs in the time window")
    time_window_minutes: int = Field(..., ge=1, description="Time window in minutes used for evaluation")
    trigger_threshold: int = Field(..., ge=1, description="Threshold that triggered the alert")
    timestamp: datetime = Field(..., description="Time when the alert was generated")

@router.get("/alerts", response_model=List[AlertResponse])
async def get_alerts(
    minutes: int = Query(5, ge=1, le=60, description="Time window to check (1-60 minutes)"),
    error_threshold: int = Query(5, ge=1, le=1000, description="Trigger alert if ERROR count exceeds this"),
    db: Session = Depends(get_db)
) -> List[AlertResponse]:
    """
    Check if ERROR logs exceed the threshold within a given time window.

    Args:
        minutes (int): Time window to check (default: 5).
        error_threshold (int): Trigger alert if ERROR count exceeds this.
        db (Session): Database session.

    Returns:
        List[AlertResponse]: List of triggered alerts (empty if none).
    """
    try:
        time_limit = datetime.utcnow() - timedelta(minutes=minutes)
        error_count = (
            db.query(Log)
            .filter(Log.level == LogLevelEnum.ERROR.value, Log.timestamp >= time_limit)
            .count()
        )

        if error_count > error_threshold:
            return [
                AlertResponse(
                    alert="High ERROR rate detected",
                    error_count=error_count,
                    time_window_minutes=minutes,
                    trigger_threshold=error_threshold,
                    timestamp=datetime.utcnow()
                )
            ]
        return [] 

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Alert check failed: {str(e)}")