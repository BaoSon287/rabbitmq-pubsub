from scripts.lab import SERVICES, STUDENT, main, require


def experiment(lab):
    for name in SERVICES:
        lab.start(name)
    earlier = lab.send("send", STUDENT, "INT2210", "4")
    lab.verify(earlier)
    lab.start("statistics")
    ids = lab.send("send", STUDENT, "INT2208", "3")
    ids += lab.send("send", "SV02", "INT2208", "3")
    lab.verify(earlier + ids)
    lab.verify(ids, ("statistics",))
    require("Sĩ số INT2208 | 2 sinh viên" in (lab.folder / "statistics.log").read_text(),
            "Sai sĩ số môn học")


if __name__ == "__main__":
    main("Q4", experiment)
