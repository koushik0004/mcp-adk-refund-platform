from contextlib import asynccontextmanager
import sqlite3
from pathlib import Path
from typing import Literal
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

DB_PATH = Path(__file__).resolve().parent.parent / "happy_math_subscription.db"

def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

app = FastAPI(title="Happy Math Subscription Refund API")

class RefundRequestCreate(BaseModel):
    reason: str = Field(min_length=1)

class RefundStatusPatch(BaseModel):
    status: Literal["active", "refund_requested", "refunded"]
    refund_reason: str | None = None

class RefundCreate(BaseModel):
    order_id: str = Field(min_length=1)
    amount: float = Field(gt=0)
    reason: str = Field(min_length=1)

class RefundStatusUpdate(BaseModel):
    status: Literal["approved", "rejected"]

@app.get("/enrollments/{enrollment_id}")
def get_enrollment(enrollment_id: str):
    with get_conn() as conn:
        row = conn.execute(
            """
            SELECT
                e.enrollment_id,
                e.student_id,
                s.name AS student_name,
                s.email AS student_email,
                e.course_id,
                c.course_name,
                c.price AS course_price,
                e.purchased_at,
                e.amount_paid,
                e.completion_percent,
                e.status,
                e.refund_reason
            FROM enrollments e
            JOIN students s ON s.student_id = e.student_id
            JOIN courses c ON c.course_id = e.course_id
            WHERE e.enrollment_id = ?
            """,
            (enrollment_id,),
        ).fetchone()

    if not row:
        raise HTTPException(status_code=404, detail="Enrollment not found")
    return dict(row)

@app.get("/enrollments")
def list_student_enrollments(student_id: str | None = None):
    with get_conn() as conn:
        student = conn.execute(
            "SELECT student_id FROM students WHERE student_id = ?",
            (student_id,),
        ).fetchone()
        if not student:
            raise HTTPException(status_code=404, detail="Student not found")

        rows = conn.execute(
            """
            SELECT
                e.enrollment_id,
                e.student_id,
                e.course_id,
                c.course_name,
                e.purchased_at,
                e.amount_paid,
                e.completion_percent,
                e.status,
                e.refund_reason
            FROM enrollments e
            JOIN courses c ON c.course_id = e.course_id
            WHERE e.student_id = ?
            ORDER BY e.enrollment_id
            """,
            (student_id,),
        ).fetchall()
    return [dict(row) for row in rows]

@app.post("/enrollments/{enrollment_id}/request-refund")
def request_refund(enrollment_id: str, payload: RefundRequestCreate):
    with get_conn() as conn:
        row = conn.execute(
            "SELECT enrollment_id, status FROM enrollments WHERE enrollment_id = ?",
            (enrollment_id,),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Enrollment not found")
        if row["status"] != "active":
            raise HTTPException(
                status_code=409,
                detail=f"Cannot request refund when status is '{row['status']}'",
            )
        conn.execute(
            """
            UPDATE enrollments
            SET status = 'refund_requested', refund_reason = ?
            WHERE enrollment_id = ?
            """,
            (payload.reason, enrollment_id),
        )
        conn.commit()
        updated = conn.execute(
            "SELECT * FROM enrollments WHERE enrollment_id = ?",
            (enrollment_id,),
        ).fetchone()

    return dict(updated)

@app.patch("/enrollments/{enrollment_id}/status")
def update_enrollment_status(enrollment_id: str, payload: RefundStatusPatch):
    try:
        with get_conn() as conn:
            cur = conn.execute(
                """
                UPDATE enrollments
                SET status = ?, refund_reason = COALESCE(?, refund_reason)
                WHERE enrollment_id = ?
                """,
                (payload.status, payload.refund_reason, enrollment_id),
            )
            conn.commit()
            if cur.rowcount == 0:
                raise HTTPException(status_code=404, detail="Enrollment not found")

            updated = conn.execute(
                "SELECT * FROM enrollments WHERE enrollment_id = ?",
                (enrollment_id,),
            ).fetchone()
        return dict(updated)
    
    except sqlite3.IntegrityError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc