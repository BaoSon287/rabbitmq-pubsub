from scripts.lab import SERVICES, STUDENT, main


def experiment(lab):
    for name in SERVICES:
        lab.start(name)
    ids = lab.send("send", STUDENT, "INT2208", "3")
    lab.verify(ids)
    lab.total(1_500_000)


if __name__ == "__main__":
    main("Q1", experiment)
