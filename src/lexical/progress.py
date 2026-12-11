"""Terminal progress for the lexical build command."""
import sys
import time


class TerminalProgress:
    def __init__(self):
        self.stream = sys.stderr
        self.terminal = self.stream.isatty()
        self.last = None
        self.updated = 0.0
        self.width = 0

    def __call__(self, label, completed, total, detail=""):
        now = time.monotonic()
        stage = (label, detail)
        finished = total is not None and completed >= total
        if stage == self.last and not finished and now - self.updated < (0.25 if self.terminal else 30):
            return
        if stage != self.last:
            self.close()
        if total is None:
            line = f"{label} | {detail}"
        else:
            fraction = min(1.0, completed / total) if total else 1.0
            filled = int(20 * fraction)
            bar = "#" * filled + "-" * (20 - filled)
            line = f"{label} [{bar}] {fraction:6.1%} ({completed:,}/{total:,})"
            if detail:
                line += f" | {detail}"
        if self.terminal:
            print("\r" + line.ljust(self.width), end="", file=self.stream, flush=True)
            self.width = len(line)
        else:
            print(line, file=self.stream, flush=True)
        self.last = stage
        self.updated = now

    def close(self):
        if self.width:
            print(file=self.stream, flush=True)
            self.width = 0
