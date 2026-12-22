"""Static reachability inventory. Import paths do not certify runtime inference."""
from pathlib import Path
import ast
import re
import sys
from importlib.util import resolve_name

root = Path(__file__).resolve().parents[1]
backend = root / "backend/src"
frontend = root / "frontend/src"
def module(path):
    return ".".join(path.relative_to(backend).with_suffix("").parts).removesuffix(".__init__")

py = {module(f):f for f in backend.rglob("*.py")}
js = {f.resolve() for f in frontend.rglob("*") if f.suffix in {".js",".jsx",".css"}}
graph = {}
for name, f in py.items():
    package = name if f.name == "__init__.py" else name.rpartition(".")[0]
    imports = set()
    for node in ast.walk(ast.parse(f.read_text(encoding="utf-8-sig"))):
        if isinstance(node, ast.Import):
            imports.update(n.name for n in node.names)
        if isinstance(node, ast.ImportFrom):
            base = resolve_name("." * node.level + (node.module or ""), package)
            imports.add(base)
            imports.update(base + "." + n.name for n in node.names)
    graph[f] = {py[n] for n in imports if n in py}
    graph[f].update(py[n] for n in py if name.startswith(n+"."))
for f in js:
    graph[f] = set()
    for rel in re.findall(r"""(?:from\s*|import\s*|import\s*\(\s*)["'](\.[^"']+)["']""", f.read_text(encoding="utf-8-sig")):
        for ext in ("",".js",".jsx","/index.js"):
            other=(f.parent/(rel+ext)).resolve()
            if other in js:
                graph[f].add(other)
                break

seen=set()
todo=[py["eval_engine.main"],frontend/"main.jsx"]
while todo:
    f=todo.pop()
    if f not in seen:
        seen.add(f)
        todo.extend(graph[f]-seen)

items = ["# Source inventory", "", "Static imports from the API and React entry points include conditional imports. A path indicates possible use only. Standalone scripts, runtime loading and data flow require separate review. The signals column flags code for inspection, including legitimate uses.", "", "| Module | Import path from entry | Review signals |", "|---|---|---|"]
terms={"sample":r"sampleSpeech|sampleBank|simulat|dummy|mockData","random":r"np\.random|Math\.random","fixed trend":r"placeholder for trend","preview":r"practice preview","fallback":r"fallback","model":r"WhisperModel|SentenceTransformer|CascadeClassifier"}
for f in sorted(graph, key=lambda p:p.as_posix().lower()):
    src=f.read_text(encoding="utf-8-sig")
    flags=", ".join(k for k,v in terms.items() if re.search(v,src,re.I))
    items.append(f"| {f.relative_to(root).as_posix()} | {'Found' if f in seen else 'Untraced'} | {flags or '—'} |")
out=root/"docs/SOURCE_INVENTORY.md"
body="\n".join(items)+"\n"
if "--check" in sys.argv:
    if out.read_text(encoding="utf8")!=body:
        raise SystemExit("Stale inventory. Run python tools/inventory.py")
else:
    out.write_bytes(body.encode())
print(len(graph),"modules,",len(seen),"statically reachable")
