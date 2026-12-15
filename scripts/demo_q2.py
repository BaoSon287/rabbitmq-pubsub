from scripts.lab import SERVICES, STUDENT, main, require


def experiment(lab):
    for name in SERVICES:
        lab.start(name, "--shared")
    ids = lab.send("--shared", "five", STUDENT)
    require(len(set(ids)) == 5, "Các UUID phải khác nhau")
    lab.verify(ids, shared=True)


if __name__ == "__main__":
    main("Q2", experiment)
