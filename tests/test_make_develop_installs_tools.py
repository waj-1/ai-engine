"""Every tool a Makefile target runs as `$(PY) -m <tool>` must be installed by `make develop`.

`make lint` runs flake8 and `make format` runs black, but `make develop` only
installed requirements.lock, which has neither, so both targets failed with
"No module named ..." right after a clean setup (#7).

Offline: a parse of the Makefile and the requirement files it installs.
"""

import re
from pathlib import Path

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

_ROOT = Path(__file__).resolve().parents[1]
MAKEFILE = _ROOT / "Makefile"
DEV = _ROOT / "requirements-dev.txt"


def _recipe(target: str) -> str:
    """Return the recipe lines of *target* in the Makefile."""
    lines = MAKEFILE.read_text().splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith(f"{target}:"))
    recipe = []
    for line in lines[start + 1 :]:
        if not line.startswith("\t"):
            break
        recipe.append(line)
    return "\n".join(recipe)


def _requirements(path: Path) -> dict:
    """Return {canonical_name: Requirement} for *path*, following `-r` includes."""
    parsed = {}
    for raw in path.read_text().splitlines():
        line = raw.split("#", 1)[0].strip()
        if line.startswith("-r "):
            parsed.update(_requirements(path.parent / line[3:].strip()))
        elif line and not line.startswith("-"):
            req = Requirement(line)
            parsed[canonicalize_name(req.name)] = req
    return parsed


def test_make_develop_installs_every_tool_the_makefile_runs():
    installed = {}
    for name in re.findall(r" -r (\S+)", _recipe("develop")):
        installed.update(_requirements(_ROOT / name))

    tools = set(re.findall(r"\$\(PY\) -m ([A-Za-z0-9_.-]+)", MAKEFILE.read_text()))
    missing = sorted(t for t in tools if canonicalize_name(t) not in installed)
    assert not missing, (
        f"`make develop` does not install {missing}, so the Makefile targets that "
        "run them fail after a clean setup. Pin them in requirements-dev.txt."
    )


def test_dev_tools_are_pinned():
    assert DEV.exists(), f"{DEV.name} is missing."
    floating = [
        str(req)
        for req in _requirements(DEV).values()
        if not (len(req.specifier) == 1 and str(req.specifier).startswith("=="))
    ]
    assert not floating, f"Pin every dev tool with `==`: {floating}"
