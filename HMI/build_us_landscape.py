#!/usr/bin/env python3
"""Builds the US landscape HMI from the EU one.

Reads the nxwright source folder HMI-EU, and replaces the source folder
HMI-US/landscape/nspanel_US_L. Everything is the same as in the EU version, but:

- everything on a page is shifted to the right, to center it;
- the panel reports the model us-l;
- program.nx does not run lcd_dev;
- the screensavers do not show the strip that asks to change the model to us-l/p.

Do not edit the US landscape folder by hand: change HMI-EU, and run this script.
"""

import re
import shutil
import sys
import tomllib
from pathlib import Path

HMI = Path(__file__).resolve().parent
SOURCE = HMI / "HMI-EU"
TARGET = HMI / "HMI-US" / "landscape" / "nspanel_US_L"

NAME = "nspanel_US_L"
SHIFT = 15
SCREEN_WIDTH = 480

# Code that puts something at a fixed x would not move with the components.
FIXED_X = re.compile(r"^\s*(?:(?:xstr|xpic|picq?|fill|line|draw|cirs?|qrcode)\s+\d+\s*,|\w+\.x\s*=\s*\d+\s*$)")


def replace(text, old, new, where):
    """Replaces old, and fails if the EU version no longer has it as expected."""
    found = text.count(old)
    if found != 1:
        sys.exit(f"{where}: expected {old!r} once, found {found}")
    return text.replace(old, new)


def shifted(component):
    """The x and w of a component in the US landscape version."""
    x, w = component["x"], component["w"]
    if x == 0 and w >= SCREEN_WIDTH - 1:
        return x, w  # a background covers the whole screen
    if component["type"] == "hotspot":
        # A swipe area at an edge of the screen still reaches that edge.
        left = 0 if x == 0 else x + SHIFT
        return left, min(x + w + SHIFT, SCREEN_WIDTH) - left
    return min(x + SHIFT, SCREEN_WIDTH - w), w


def shift_page(text, where):
    head, *blocks = re.split(r"(?m)^(?=\[\[component\]\]$)", text)
    components = tomllib.loads(text).get("component", [])
    if len(blocks) != len(components):
        sys.exit(f"{where}: cannot tell its components apart")
    for i, component in enumerate(components):
        if "x" not in component:
            continue
        for key, value in zip("xw", shifted(component)):
            blocks[i], count = re.subn(rf"(?m)^{key} = \d+$", f"{key} = {value}", blocks[i])
            if count != 1:
                sys.exit(f"{where}: cannot set {key} of {component['name']}")
    return head + "".join(blocks)


def remove_model_strip(text, where):
    """Removes the component m0 of a screensaver: its page file, or its code."""
    if where.endswith(".page.toml"):
        pattern = r'(?m)^\[\[component\]\]\nname = "m0"\n(?:(?!\[).*\n?)*'
    else:
        text, clicks = re.subn(r"(?m)^( *)click m0,1$", r"\1//click m0,1", text)
        pattern = r"(?m)^on m0\.down:\n(?:(?!on ).*\n?)*"
        if not clicks:
            sys.exit(f"{where}: expected click m0,1")
    text, count = re.subn(pattern, "", text)
    if count != 1:
        sys.exit(f"{where}: cannot remove m0")
    return text


def main():
    files = {p.relative_to(SOURCE).as_posix(): p.read_bytes()
             for p in sorted(SOURCE.rglob("*")) if p.is_file() and not p.name.startswith(".")}

    def edit(name, change):
        files[name] = change(files[name].decode("utf-8")).encode("utf-8")

    edit("app.toml", lambda t: replace(t, 'name = "nspanel"\n', f'name = "{NAME}"\n', "app.toml"))
    edit("program.nx", lambda t: replace(t, "\nlcd_dev ", "\n//lcd_dev ", "program.nx"))
    edit("pages/pageStartup.nx",
         lambda t: replace(t, '+tVersion.txt+",eu"', '+tVersion.txt+",us-l"', "pageStartup.nx"))
    for page in "screensaver", "screensaver2", "screensaver3":
        for name in f"pages/{page}.page.toml", f"pages/{page}.nx":
            edit(name, lambda t: remove_model_strip(t, name))

    for name in files:
        if name.endswith(".page.toml"):
            edit(name, lambda t: shift_page(t, name))
        elif name.endswith(".nx"):
            for number, line in enumerate(files[name].decode("utf-8").splitlines(), 1):
                if FIXED_X.match(line):
                    sys.exit(f"{name}:{number}: a fixed x is not shifted, use a component's x: {line.strip()}")

    if TARGET.exists():
        if tomllib.loads((TARGET / "app.toml").read_text("utf-8")).get("name") != NAME:
            sys.exit(f"{TARGET} is not the {NAME} source folder")
        shutil.rmtree(TARGET)
    for name, content in files.items():
        path = TARGET / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    print(f"Wrote {TARGET}")


if __name__ == "__main__":
    main()
