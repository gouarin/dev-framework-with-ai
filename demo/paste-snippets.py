"""Paste the two snippets of the template into the project in the current folder.

What the readme of the template asks to do by hand; scene 1 of the demo does
it off screen. Run it from the project: python3 <template>/demo/paste-snippets.py
"""

import re
from pathlib import Path

SNIPPETS = Path(__file__).resolve().parents[1] / "snippets"

with open("pixi.toml", "a") as manifest:
    manifest.write("\n" + (SNIPPETS / "pixi.toml").read_text())

snippet = (SNIPPETS / "pre-commit-config.yaml").read_text()
defaults = "\n".join(re.findall(r"^default_.*$", snippet, re.MULTILINE))
local_repo = snippet.split("repos:\n", 1)[1]
config = Path(".pre-commit-config.yaml")
config.write_text(f"{defaults}\n{config.read_text()}{local_repo}")
