import threading
import time

from logcopy import LogCopier, open_shared, read_copied


class Game:
    """Writes and rotates logs the way the game does."""

    def __init__(self, folder, part_size=1000, keep=5):
        self.folder, self.part_size, self.keep, self.n = folder, part_size, keep, 0
        folder.mkdir()
        self.f = open(folder / "debug.log", "wb")

    def path(self, i):
        return self.folder / ("debug.log" if i == 0 else f"debug.{i}.log")

    def line(self):
        data = f"FU|{self.n}|EXPAND|a|b|c|\n".encode()
        if self.f.tell() + len(data) > self.part_size:
            self.f.close()
            self.path(self.keep).unlink(missing_ok=True)
            for i in range(self.keep - 1, -1, -1):
                if self.path(i).exists():
                    self.path(i).rename(self.path(i + 1))
            self.f = open(self.path(0), "wb")
        self.f.write(data)
        self.f.flush()
        self.n += 1


def numbers(out):
    return [int(line.split("|")[1]) for line in read_copied(out).splitlines()]


def test_no_lost_or_repeated_lines_across_rotations(tmp_path):
    g = Game(tmp_path / "logs")
    c = LogCopier(g.folder, tmp_path / "out")
    for i in range(3000):
        g.line()
        if i % 70 == 0:
            assert c.poll()[1] is False
    c.poll()
    assert numbers(tmp_path / "out") == list(range(3000))


def test_state_survives_restart_of_the_copier(tmp_path):
    g = Game(tmp_path / "logs")
    for _ in range(12):
        for _ in range(60):
            g.line()
        LogCopier(g.folder, tmp_path / "out").poll()
    assert numbers(tmp_path / "out") == list(range(720))


def test_gap_is_reported_when_polling_is_too_slow(tmp_path):
    g = Game(tmp_path / "logs", keep=2)
    c = LogCopier(g.folder, tmp_path / "out")
    g.line()
    c.poll()
    for _ in range(1000):
        g.line()
    assert c.poll()[1] is True
    assert c.state["gaps"] == 1


def test_new_session_is_not_a_gap(tmp_path):
    g = Game(tmp_path / "logs")
    c = LogCopier(g.folder, tmp_path / "out")
    g.line()
    c.poll()
    g.f.close()
    g.path(0).rename(tmp_path / "old.log")      # a restarted game has a brand new file
    g.f = open(g.path(0), "wb")
    c.new_session()
    g.line()
    assert c.poll()[1] is False
    assert numbers(tmp_path / "out") == [0, 1]


def test_reading_does_not_block_the_games_rotation(tmp_path):
    p = tmp_path / "debug.log"
    p.write_bytes(b"x\n")
    with open_shared(p) as f:
        p.rename(tmp_path / "debug.1.log")
        (tmp_path / "debug.1.log").unlink()
        assert f.read() == b"x\n"


def test_copying_while_the_game_writes(tmp_path):
    g = Game(tmp_path / "logs", part_size=8000)
    c = LogCopier(g.folder, tmp_path / "out")
    errors = []

    def write():
        try:
            for i in range(4000):
                g.line()
                if i % 20 == 0:
                    time.sleep(0.001)       # still far faster than the real game
        except OSError as e:
            errors.append(e)

    t = threading.Thread(target=write)
    t.start()
    gaps = 0
    while t.is_alive():
        gaps += c.poll()[1]
    t.join()
    gaps += c.poll()[1]
    assert not errors
    assert gaps == 0
    assert numbers(tmp_path / "out") == list(range(4000))
