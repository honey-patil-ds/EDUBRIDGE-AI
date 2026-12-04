import csv
from io import StringIO

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import and_
from sqlalchemy.orm import Session

from app.api.dependencies import require_roles
from app.core.database import get_db
from app.models.entities import (
    Application, AuditLog, Company, Job, Role, StudentProfile, User,
)

router = APIRouter(tags=["Reports"])
MAX_REPORT_ROWS = 10000


def _spreadsheet_safe(value: object) -> str:
    text = "" if value is None else str(value)
    if text.lstrip().startswith(("=", "+", "-", "@")) or text.startswith(("\t", "\r")):
        return f"'{text}"
    return text


@router.get("/placements")
def placement_report(
    status: str | None = Query(default=None, max_length=30),
    job_id: str | None = Query(default=None, max_length=100),
    user: User = Depends(require_roles("tpo", "admin")),
    db: Session = Depends(get_db),
) -> Response:
    if user.role == Role.TPO and not user.college_id:
        raise HTTPException(status_code=403, detail="Institution membership is required")

    query = db.query(
        Job.title,
        Company.name,
        User.name,
        Application.status,
        Application.match_percentage,
        StudentProfile.cgpa,
        Application.applied_at,
    ).select_from(Application).join(Job, and_(
        Job.id == Application.job_id,
        Job.college_id == Application.college_id,
    )).join(Company, Company.id == Job.company_id).join(
        User,
        and_(
            User.id == Application.student_id,
            User.college_id == Application.college_id,
        ),
    ).outerjoin(
        StudentProfile,
        and_(
            StudentProfile.user_id == User.id,
            StudentProfile.college_id == Application.college_id,
        ),
    )
    if user.role == Role.TPO or user.college_id:
        query = query.filter(Application.college_id == user.college_id)
    normalized_status = status.strip() if status and status.strip() else None
    if normalized_status:
        query = query.filter(Application.status == normalized_status)
    if job_id:
        query = query.filter(Application.job_id == job_id)

    row_count = query.count()
    if row_count > MAX_REPORT_ROWS:
        raise HTTPException(
            status_code=413,
            detail=f"Report contains more than {MAX_REPORT_ROWS} rows; filter by job or status",
        )

    output = StringIO()
    writer = csv.writer(output, lineterminator="\r\n")
    writer.writerow(("Job title", "Company", "Student", "Application status", "Match percent", "CGPA", "Applied at"))
    for row in query.order_by(Application.applied_at.desc()).all():
        writer.writerow((
            _spreadsheet_safe(row[0]),
            _spreadsheet_safe(row[1]),
            _spreadsheet_safe(row[2]),
            _spreadsheet_safe(row[3]),
            row[4],
            row[5] if row[5] is not None else "",
            row[6].isoformat(),
        ))

    db.add(AuditLog(
        college_id=user.college_id,
        user_id=user.id,
        action="PLACEMENT_REPORT_EXPORTED",
        details=f"rows={row_count}",
    ))
    db.commit()
    return Response(
        content=f"\ufeff{output.getvalue()}",
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="placement-report.csv"'},
    )
