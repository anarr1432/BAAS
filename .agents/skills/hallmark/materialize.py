#!/usr/bin/env python3
"""Materialize the pinned, offline Hallmark skill into a new temporary directory."""
import base64
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import shutil
import tempfile


def materialize(package):
    package = Path(package).resolve()
    manifest = json.loads((package / "manifest.json").read_text(encoding="utf-8"))
    target = Path(tempfile.mkdtemp(prefix="hallmark-skill-"))
    try:
        seen = set()
        for row in manifest["files"]:
            name = row["path"]
            dest = PurePosixPath(name)
            if dest.is_absolute() or ".." in dest.parts or not dest.parts or name in seen:
                raise ValueError("Invalid file path in Hallmark manifest")
            seen.add(name)
            sha = row["sha"]
            if not re.fullmatch("[0-9a-f]{40}", sha):
                raise ValueError("Invalid object identifier in Hallmark manifest")
            if row.get("base64"):
                raw = base64.b64decode((package / "previews" / (sha + ".b64")).read_bytes(), validate=True)
            else:
                source_name = "SKILL.upstream.md" if name == "SKILL.md" else Path(*dest.parts)
                source = (package / "files" / source_name).resolve(strict=True)
                if not source.is_relative_to(package / "files"):
                    raise ValueError("Hallmark source escapes package")
                raw = source.read_bytes()
            obj = b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw
            if len(raw) != row["size"] or hashlib.sha1(obj).hexdigest() != sha:
                raise ValueError("Hallmark checksum mismatch: " + name)
            out = target.joinpath(*dest.parts)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(raw)
            if row["mode"] == "100755":
                out.chmod(0o755)
        if "SKILL.md" not in seen:
            raise ValueError("Hallmark package has no skill entry")
        return target
    except Exception:
        shutil.rmtree(target)
        raise


if __name__ == "__main__":
    print(materialize(Path(__file__).resolve().parent / "vendor"))
