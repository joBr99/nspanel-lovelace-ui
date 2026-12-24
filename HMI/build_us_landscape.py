#!/usr/bin/env python3
"""Builds the US landscape HMI from the EU one.

Reads the nxwright source folder HMI-EU, and replaces the source folder
HMI-US/landscape/nspanel_US_L. Both use the code in the folder shared. Everything is the same as in the EU version, but:

- everything on a page is shifted to the right, to center it;
- the panel reports the model us-l;
- program.nx does not run lcd_dev;
- the screensavers do not show the strip that asks to change the model to us-l/p.

Do not edit the US landscape folder by hand: change HMI-EU or shared, and run
this script.
"""

import os
import re
import shutil
import sys
import tomllib
from pathlib import Path

HMI = Path(__file__).resolve().parent
SOURCE = HMI / "HMI-EU"
TARGET = HMI / "HMI-US" / "landscape" / "nspanel_US_L"
SHARED = HMI / "shared"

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
    """Removes the component m0 of a screensaver, where the strip is drawn."""
    text, count = re.subn(r'(?m)^\[\[component\]\]\nname = "m0"\n(?:(?!\[).*\n?)*', "", text)
    if count != 1:
        sys.exit(f"{where}: cannot remove m0")
    return text


def check_fixed_x(text, where):
    for number, line in enumerate(text.splitlines(), 1):
        if FIXED_X.match(line):
            sys.exit(f"{where}:{number}: a fixed x is not shifted, use a component's x: {line.strip()}")


def main():
    if not (SOURCE / "shared").is_dir():
        sys.exit(f"{SOURCE / 'shared'} is not a link to a folder. On Windows, run "
                 "git config core.symlinks true, and check the file out again.")
    files = {p.relative_to(SOURCE).as_posix(): p.read_bytes()
             for p in sorted(SOURCE.rglob("*"))
             if p.is_file() and not p.name.startswith(".") and SOURCE / "shared" not in p.parents}

    def edit(name, change):
        files[name] = change(files[name].decode("utf-8")).encode("utf-8")

    edit("app.toml", lambda t: replace(t, 'name = "nspanel"\n', f'name = "{NAME}"\n', "app.toml"))
    edit("program.nx", lambda t: replace(t, "\nlcd_dev ", "\n//lcd_dev ", "program.nx"))
    del files["lib/model_hint.nx"]
    edit("pages/pageStartup.nx",
         lambda t: replace(t, 'const MODEL = "eu"\n', 'const MODEL = "us-l"\n', "pageStartup.nx"))
    for page in "screensaver", "screensaver2", "screensaver3":
        edit(f"pages/{page}.page.toml", lambda t: remove_model_strip(t, page))
        edit(f"pages/{page}.nx",
             lambda t: replace(t, "../lib/model_hint.nx", "../shared/lib/model_hint_none.nx", page))

    for name in files:
        if name.endswith(".page.toml"):
            edit(name, lambda t: shift_page(t, name))
        elif name.endswith(".nx"):
            check_fixed_x(files[name].decode("utf-8"), name)
    for path in sorted(SHARED.rglob("*.nx")):
        check_fixed_x(path.read_text("utf-8"), path.relative_to(HMI))

    if TARGET.exists():
        if tomllib.loads((TARGET / "app.toml").read_text("utf-8")).get("name") != NAME:
            sys.exit(f"{TARGET} is not the {NAME} source folder")
        shutil.rmtree(TARGET)
    for name, content in files.items():
        path = TARGET / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    (TARGET / "shared").symlink_to(os.path.relpath(SHARED, TARGET), target_is_directory=True)
    print(f"Wrote {TARGET}")


if __name__ == "__main__":
    main()
