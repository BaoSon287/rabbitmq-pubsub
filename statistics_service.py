from common import run_with_db


def setup(db):
    db.execute("CREATE TABLE IF NOT EXISTS enrollment (course TEXT, student TEXT, PRIMARY KEY(course, student))")

    def count(event):
        course = event["course_id"]
        with db:
            db.execute("INSERT OR IGNORE INTO enrollment VALUES (?, ?)", (course, event["student_id"]))
            size = db.execute("SELECT COUNT(*) FROM enrollment WHERE course = ?", (course,)).fetchone()[0]
        return f"Sĩ số {course} | {size} sinh viên"

    return count


if __name__ == "__main__":
    run_with_db("statistics", setup, shared=False)
