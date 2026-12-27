"""Diagnostic history, incidents, remediations, verifications, and audit log endpoints."""

from typing import List, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database.models import (
    AuditLog,
    DetectedIncident,
    DiagnosticReport,
    RemediationRecord,
    VerificationRecord,
)
from app.database.schemas import (
    AuditLogOut,
    DiagnosticReportSummaryOut,
    IncidentOut,
    RemediationRecordOut,
    VerificationRecordOut,
)
from app.database.session import get_db

router = APIRouter(prefix="/api/history", tags=["history"])


@router.get("/reports", response_model=List[DiagnosticReportSummaryOut])
def history_reports(limit: int = Query(default=50, ge=1, le=200), db: Session = Depends(get_db)):
    return db.query(DiagnosticReport).order_by(DiagnosticReport.created_at.desc()).limit(limit).all()


@router.get("/incidents", response_model=List[IncidentOut])
def history_incidents(
    namespace: Optional[str] = Query(default=None),
    severity: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=300),
    db: Session = Depends(get_db),
):
    q = db.query(DetectedIncident)
    if namespace:
        q = q.filter(DetectedIncident.namespace == namespace)
    if severity:
        q = q.filter(DetectedIncident.severity == severity)
    return q.order_by(DetectedIncident.detected_at.desc()).limit(limit).all()


@router.get("/remediations", response_model=List[RemediationRecordOut])
def history_remediations(limit: int = Query(default=100, ge=1, le=300), db: Session = Depends(get_db)):
    return db.query(RemediationRecord).order_by(RemediationRecord.executed_at.desc()).limit(limit).all()


@router.get("/verifications", response_model=List[VerificationRecordOut])
def history_verifications(limit: int = Query(default=100, ge=1, le=300), db: Session = Depends(get_db)):
    return db.query(VerificationRecord).order_by(VerificationRecord.verified_at.desc()).limit(limit).all()


@router.get("/audit-logs", response_model=List[AuditLogOut])
def history_audit_logs(
    namespace: Optional[str] = Query(default=None),
    outcome: Optional[str] = Query(default=None),
    limit: int = Query(default=150, ge=1, le=500),
    db: Session = Depends(get_db),
):
    q = db.query(AuditLog)
    if namespace:
        q = q.filter(AuditLog.namespace == namespace)
    if outcome:
        q = q.filter(AuditLog.outcome == outcome)
    return q.order_by(AuditLog.created_at.desc()).limit(limit).all()
