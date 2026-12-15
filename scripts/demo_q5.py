from scripts.lab import STUDENT, main, require


def experiment(lab):
    lab.write("A. Tắt chống trùng (--no-dedup)")
    lab.start("tuition", "--no-dedup")
    event_id, = lab.send("send", STUDENT, "INT2208", "3")
    lab.verify([event_id], ("tuition",))
    lab.total(1_500_000)

    def replay(deliveries, expected, clean=False):
        require(lab.send("replay", event_id) == [event_id], "Replay đổi UUID")
        lab.verify([event_id] * deliveries, ("tuition",))
        lab.total(expected, fresh=clean)

    replay(2, 3_000_000)
    lab.stop("tuition")

    lab.write("B. Bật chống trùng, SQLite sạch")
    lab.start("tuition", fresh=True)
    replay(3, 1_500_000, clean=True)
    lab.stop("tuition")
    lab.write("Khởi động lại, dùng lại SQLite của B")
    lab.start("tuition", fresh=True)
    replay(4, 1_500_000, clean=True)
    require("Bỏ qua thông báo trùng" in (lab.folder / "tuition.log").read_text(), "Thiếu log trùng")


if __name__ == "__main__":
    main("Q5", experiment)
