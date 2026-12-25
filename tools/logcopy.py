"""Copy debug.log and its rotated parts while the game runs, without losing lines.

    python tools/logcopy.py --out worlds/1/log --interval 300

The game renames debug.log -> debug.1.log -> ... and deletes the oldest part.
Each part is followed by its file identity, which survives renaming, so only new bytes are
copied and nothing is copied twice. If the part that was newest last time has disappeared,
lines were lost in between: that is reported as a gap.
"""
import argparse
import ctypes
import json
import msvcrt
import os
import re
import time
from ctypes import wintypes
from pathlib import Path

_k32 = ctypes.WinDLL("kernel32", use_last_error=True)
_k32.CreateFileW.restype = wintypes.HANDLE
_k32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
                             wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
_INVALID = wintypes.HANDLE(-1).value


def open_shared(path):
    """Open for reading without stopping the game from renaming or deleting the file."""
    handle = _k32.CreateFileW(str(path), 0x80000000, 0x1 | 0x2 | 0x4, None, 3, 0x80, None)
    if handle == _INVALID:
        raise ctypes.WinError(ctypes.get_last_error())
    return os.fdopen(msvcrt.open_osfhandle(handle, os.O_RDONLY | os.O_BINARY), "rb")


class LogCopier:
    def __init__(self, logs_dir, out_dir, name="debug"):
        self.logs = Path(logs_dir)
        self.out = Path(out_dir)
        self.name = name
        self.out.mkdir(parents=True, exist_ok=True)
        self.state_file = self.out / f"{name}.state.json"
        self.state = {"next": 1, "newest": None, "parts": {}, "gaps": 0}
        if self.state_file.exists():
            self.state = json.loads(self.state_file.read_text(encoding="utf-8"))

    def new_session(self):
        """Call when the game is started again: its logs start afresh."""
        self.state["newest"] = None

    def _parts(self):
        """Open every part; return [(identity, file)] from the oldest to the newest."""
        rx = re.compile(re.escape(self.name) + r"(?:\.(\d+))?\.log$")
        found = {}
        # A listing taken in the middle of a rotation can miss a name, so it only gives the range.
        # Parts are then opened by ascending number. The game renames N to N+1, so a part that
        # moves meanwhile is met again later, never missed.
        last = max((int(m[1] or 0) for p in self.logs.iterdir() if (m := rx.match(p.name))), default=0)
        for i in range(last + 3):
            path = self.logs / (f"{self.name}.log" if i == 0 else f"{self.name}.{i}.log")
            try:
                f = open_shared(path)
            except OSError:
                continue
            ident = str(os.fstat(f.fileno()).st_ino)
            if ident in found:
                f.close()
            else:
                found[ident] = f
        return list(found.items())[::-1]

    def poll(self):
        """Copy what is new. Returns (bytes copied, True if lines were lost)."""
        parts = self._parts()
        copied, gap = 0, False
        try:
            ids = [i for i, _ in parts]
            if self.state["newest"] and ids and self.state["newest"] not in ids:
                gap = True
                self.state["gaps"] += 1
            for ident, f in parts:
                size = os.fstat(f.fileno()).st_size
                rec = self.state["parts"].get(ident)
                if rec is None or size < rec["size"]:       # new part, or the file was cleared
                    rec = {"file": f"{self.name}.{self.state['next']:05d}.log", "size": 0}
                    self.state["next"] += 1
                    self.state["parts"][ident] = rec
                if size > rec["size"]:
                    f.seek(rec["size"])
                    data = f.read(size - rec["size"])
                    with open(self.out / rec["file"], "r+b" if (self.out / rec["file"]).exists() else "wb") as o:
                        o.seek(rec["size"])
                        o.write(data)
                    rec["size"] += len(data)
                    copied += len(data)
            if ids:
                self.state["newest"] = ids[-1]
        finally:
            for _, f in parts:
                f.close()
        tmp = self.state_file.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.state), encoding="utf-8")
        tmp.replace(self.state_file)
        return copied, gap


def read_copied(out_dir, name="debug"):
    """All copied text in order."""
    files = sorted(Path(out_dir).glob(f"{name}.[0-9]*.log"))
    return b"".join(f.read_bytes() for f in files).decode("utf-8", errors="replace")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--logs", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--interval", type=float, default=300)
    p.add_argument("--once", action="store_true")
    a = p.parse_args()
    c = LogCopier(a.logs, a.out)
    while True:
        copied, gap = c.poll()
        print(time.strftime("%H:%M:%S"), copied, "bytes", "GAP: lines were lost" if gap else "", flush=True)
        if a.once:
            return
        time.sleep(a.interval)


if __name__ == "__main__":
    main()
