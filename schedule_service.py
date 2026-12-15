from common import run_with_db, service_parser


def setup(db):
    db.execute("CREATE TABLE IF NOT EXISTS schedule (student TEXT, course TEXT, PRIMARY KEY(student, course))")

    def register(event):
        student = event["student_id"]
        with db:
            db.execute("INSERT OR IGNORE INTO schedule VALUES (?, ?)", (student, event["course_id"]))
            rows = db.execute("SELECT course FROM schedule WHERE student = ? ORDER BY rowid", (student,))
            courses = ", ".join(row[0] for row in rows)
        return f"Thời khóa biểu SV {student} | {courses}"

    return register


if __name__ == "__main__":
    run_with_db("schedule", setup, service_parser().parse_args().shared)
