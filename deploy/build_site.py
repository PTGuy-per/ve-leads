"""Make the folder to upload for the private preview site: site/

Copies the app's pages from ve-leads/ and leaves out what must never be on a web server:
  - leads.json and leads_admin.json: since 2026-12-16 the lead finder reads leads from the
    database, which checks who is asking. A leads file on the web server would skip that check.
  - types_admin.json, types_raw.json (staff-only, used by the admin page on this Mac)
  - notes and docs (*.md)
Run from the project folder:  python3 deploy/build_site.py
Then upload the site/ folder (see deploy/README.md).
"""
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC, OUT = ROOT / "ve-leads", ROOT / "site"
NEVER = {"leads.json", "leads_admin.json", "types_admin.json", "types_raw.json"}

if OUT.exists():
    shutil.rmtree(OUT)
OUT.mkdir()
copied = []
for p in sorted(SRC.rglob("*")):
    rel = p.relative_to(SRC)
    if p.is_dir() or p.name in NEVER or p.suffix == ".md" or p.name.startswith("."):
        continue
    dest = OUT / rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(p, dest)
    copied.append(str(rel))
# Tell browsers to always check for the newest files (the data changes weekly)
(OUT / "_headers").write_text("/*\n  Cache-Control: no-cache\n  X-Robots-Tag: noindex, nofollow\n")
assert not (OUT / "leads.json").exists() and not (OUT / "leads_admin.json").exists() and not (OUT / "types_admin.json").exists() and not (OUT / "types_raw.json").exists()
print(f"site/ ready: {len(copied)} files ({', '.join(c for c in copied if '/' not in c)})")
print("Left out: leads.json, leads_admin.json, types_admin.json, types_raw.json and *.md")
