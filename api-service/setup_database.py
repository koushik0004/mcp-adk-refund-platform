import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "happy_math_subscription.db"

def setup_database() -> None:
    if DB_PATH.exists():
        raise SystemExit(
            f"Database already exists: {DB_PATH}\n"
            "No changes were made."
        )

    now = datetime.now(timezone.utc)

    def purchased_days_ago(days: int) -> str:
        return (now - timedelta(days=days)).isoformat()
    
    connection = sqlite3.connect(DB_PATH)

    try:
        with connection:
            connection.execute("PRAGMA foreign_keys = ON")
            connection.executescript("""
                CREATE TABLE students (
                    student_id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    email TEXT NOT NULL COLLATE NOCASE UNIQUE
                );

                CREATE TABLE courses (
                    course_id TEXT PRIMARY KEY,
                    course_name TEXT NOT NULL,
                    price INTEGER NOT NULL CHECK (price >= 0)
                );

                CREATE TABLE enrollments (
                    enrollment_id TEXT PRIMARY KEY,

                    student_id TEXT NOT NULL
                        REFERENCES students(student_id),

                    course_id TEXT NOT NULL
                        REFERENCES courses(course_id),

                    purchased_at TEXT NOT NULL,

                    amount_paid INTEGER NOT NULL
                        CHECK (amount_paid >= 0),

                    completion_percent REAL NOT NULL
                        CHECK (
                            completion_percent BETWEEN 0 AND 100
                        ),

                    status TEXT NOT NULL DEFAULT 'active'
                        CHECK (
                            status IN (
                                'active',
                                'refund_requested',
                                'refunded'
                            )
                        ),

                    refund_reason TEXT
                );
            """)

            courses = [
                ("C001", "Google ADK", 1999),
                ("C002", "LLMOps", 2499),
                ("C003", "Advanced RAG", 1999),
            ]
            connection.executemany(
                "INSERT INTO courses (course_id, course_name, price) VALUES (?, ?, ?)",
                courses,
            )

            students = [
                ("STU001", "Rahul Sharma", "rahul@example.com"),
                ("STU002", "Priya Singh", "priya@example.com"),
                ("STU003", "Aman Gupta", "aman@example.com"),
                ("STU004", "Neha Verma", "neha@example.com"),
                ("STU005", "Vikram Mehta", "vikram@example.com"),
            ]
            connection.executemany(
                "INSERT INTO students (student_id, name, email) VALUES (?, ?, ?)",
                students,
            )

            enrollments = [
                ("ENR001", "STU001", "C001", purchased_days_ago(2), 1499, 15, "active", None),
                ("ENR002", "STU001", "C002", purchased_days_ago(10), 2499, 5, "active", None),
                ("ENR003", "STU002", "C001", purchased_days_ago(1), 1999, 10, "active", None),
                ("ENR004", "STU002", "C003", purchased_days_ago(3), 1999, 45, "active", None),
                ("ENR005", "STU003", "C002", purchased_days_ago(2), 2499, 10, "refund_requested", "Purchased the wrong course"),
                ("ENR006", "STU003", "C003", purchased_days_ago(4), 1999, 5, "refunded", "Changed my learning plans"),
                ("ENR007", "STU004", "C001", purchased_days_ago(6), 1999, 20, "active", None),
                ("ENR008", "STU004", "C002", purchased_days_ago(12), 2499, 60, "active", None),
                ("ENR009", "STU005", "C003", purchased_days_ago(1), 1999, 0, "active", None),
                ("ENR010", "STU005", "C002", purchased_days_ago(2), 2499, 80, "active", None),
            ]
            connection.executemany(
                """
                INSERT INTO enrollments (
                    enrollment_id,
                    student_id,
                    course_id,
                    purchased_at,
                    amount_paid,
                    completion_percent,
                    status,
                    refund_reason
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                enrollments,
            )

        print(f"Database created: {DB_PATH}")
        for table in ("courses", "students", "enrollments"):
            count = connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            print(f"{table}: {count}")

    finally:
        connection.close()

if __name__ == "__main__":
    setup_database()