#!/usr/bin/env python3
"""Build a deterministic archive from runtime files only, never private research."""

import zipfile
from pathlib import Path

root = Path(__file__).resolve().parents[1]
component = root / "custom_components" / "sensibo_extended"
output = root / "dist" / "sensibo_extended-development.zip"
output.parent.mkdir(exist_ok=True)
with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
    for path in sorted(component.rglob("*")):
        if (
            not path.is_file()
            or "__pycache__" in path.parts
            or path.suffix not in {".py", ".json", ".yaml", ".js", ".png", ".svg"}
        ):
            continue
        info = zipfile.ZipInfo(str(Path(component.name) / path.relative_to(component)))
        info.date_time = (2026, 1, 1, 0, 0, 0)
        info.compress_type = zipfile.ZIP_DEFLATED
        archive.writestr(info, path.read_bytes())
print(output)
