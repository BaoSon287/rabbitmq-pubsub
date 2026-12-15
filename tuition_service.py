from common import run_with_db, service_parser

PRICE = 500_000


def money(amount):
    return f"{amount:,}".replace(",", ".") + " VNĐ"


def setup(db, dedup=True):
    db.execute("CREATE TABLE IF NOT EXISTS processed (event_id TEXT PRIMARY KEY)")
    db.execute("CREATE TABLE IF NOT EXISTS totals (student_id TEXT PRIMARY KEY, amount INTEGER NOT NULL)")

    def charge(event):
        student = event["student_id"]
        fee = event["credits"] * PRICE
        with db:
            # INSERT mở transaction, khóa duy nhất phân xử cả khi nhiều tiến trình cùng nhận.
            duplicate = False
            if dedup:
                inserted = db.execute("INSERT INTO processed VALUES (?) ON CONFLICT DO NOTHING",
                                      (event["event_id"],))
                duplicate = inserted.rowcount == 0
            if not duplicate:
                db.execute("""
                    INSERT INTO totals VALUES (?, ?)
                    ON CONFLICT(student_id) DO UPDATE SET amount = amount + excluded.amount
                """, (student, fee))
            total = db.execute("SELECT amount FROM totals WHERE student_id = ?", (student,)).fetchone()[0]
        detail = "Bỏ qua thông báo trùng" if duplicate else f"+{money(fee)}"
        return f"SV {student} | {event['course_id']} {detail} | Tổng {money(total)}"

    return charge


if __name__ == "__main__":
    parser = service_parser()
    parser.add_argument("--no-dedup", action="store_true", help="Tắt chống trùng ở câu 5")
    args = parser.parse_args()
    run_with_db("tuition", setup, args.shared, dedup=not args.no_dedup)
