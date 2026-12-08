#!/usr/bin/env python3
"""Extract inline script blocks from www/index.html and run Node syntax checks."""
import subprocess
import tempfile
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INDEX = ROOT / "www" / "index.html"


class Collector(HTMLParser):
    def __init__(self):
        super().__init__()
        self.active = False
        self.external = False
        self.parts = []
        self.scripts = []

    def handle_starttag(self, tag, attrs):
        if tag.lower() == "script":
            self.active = True
            self.external = "src" in dict(attrs)
            self.parts = []

    def handle_data(self, data):
        if self.active and not self.external:
            self.parts.append(data)

    def handle_endtag(self, tag):
        if tag.lower() == "script" and self.active:
            if self.parts:
                self.scripts.append("".join(self.parts))
            self.active = False
            self.external = False


def main():
    parser = Collector()
    parser.feed(INDEX.read_text(encoding="utf-8"))
    if not parser.scripts:
        raise SystemExit("No inline JavaScript found")
    for code in parser.scripts:
        handle = tempfile.NamedTemporaryFile(mode="w", suffix=".js", encoding="utf-8", delete=False)
        path = Path(handle.name)
        try:
            with handle:
                handle.write(code)
            subprocess.run(["node", "--check", str(path)], check=True)
        finally:
            path.unlink(missing_ok=True)
    print(f"OK: {len(parser.scripts)} inline JavaScript block(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
