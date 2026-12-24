"""Create the redistributable Windows source and web bundle without user data."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import re
import hashlib

root = Path(__file__).resolve().parents[1]
out = root / "dist/Ajna-Windows-RC.zip"
out.parent.mkdir(exist_ok=True)
files = {"README.md", "IMPLEMENTATION_PLAN.md", "START.cmd", "start.py", "check_runtime.py",
         "backend/pyproject.toml", "web/index.html", "web/audio-processor.js", "models/README.md"}
files.update("backend/src/eval_engine/core/vision/"+name for name in ("fer.onnx","Apache-2.0.txt","NOTICE.txt"))
for folder, pattern in [("backend/src","*.py"), ("docs","*.md"), ("tools","*.py")]:
    files.update(p.relative_to(root).as_posix() for p in (root/folder).rglob(pattern))
for link in re.findall(r'(?:src|href)="\./([^"]+)"', (root/"web/index.html").read_text(encoding="utf8")):
    files.add("web/"+link)
assert any(name.startswith("web/assets/") and name.endswith(".js") for name in files)
with ZipFile(out,"w",compression=ZIP_DEFLATED) as archive:
    for name in sorted(files):
        path = root/name
        if not path.resolve().is_relative_to(root) or not path.is_file():
            raise ValueError(name)
        archive.write(path, "Ajna/"+name)
with ZipFile(out) as archive:
    if archive.testzip():
        raise ValueError("Archive integrity failed")
print(len(files), "files", out, hashlib.sha256(out.read_bytes()).hexdigest())
