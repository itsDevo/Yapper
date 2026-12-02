"""Copy the built frontend into Vercel's static public directory."""
from pathlib import Path
from shutil import copy2, copytree
from hashlib import sha256
import re

root = Path(__file__).resolve().parent.parent
frontend = root / "frontend"
public = root / "public"
for asset in (frontend / "index.html", frontend / "generated" / "app.js", frontend / "generated" / "app.css"):
    if not asset.is_file():
        raise SystemExit(f"Build the frontend first: missing {asset.relative_to(root)}")
public.mkdir(exist_ok=True)
index = (frontend / "index.html").read_text(encoding="utf-8")
for ext in ("js", "css"):
    digest = sha256((frontend / "generated" / f"app.{ext}").read_bytes()).hexdigest()[:12]
    index = re.sub(rf"generated/app\.{ext}\?v=[^\"]+", f"generated/app.{ext}?v={digest}", index)
(public / "index.html").write_text(index, encoding="utf-8")
copytree(frontend / "css", public / "css", dirs_exist_ok=True)
copytree(frontend / "generated", public / "generated", dirs_exist_ok=True)
print("Prepared public/index.html and frontend assets")
