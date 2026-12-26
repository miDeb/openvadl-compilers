"""Puts the compilers from artifacts/ into the release, together with index.json, which lists them all."""
import hashlib, json, os, shutil
from pathlib import Path
from common import HERE, OPENVADL, RELEASE, gh, published, release_exists

wanted = json.load(open("artifacts/wanted/wanted.json"))
old = {(e["version"], e["processor"]): e for e in published()}
build = {(b["version"], b["processor"]) for b in json.loads(os.environ["BUILD"])}
index, new = [], []
for w in wanted:
    key = w["version"], w["processor"]; before = old.get(key, {})
    entry = {"version": w["version"], "title": w["title"], "processor": w["processor"], "commit": before.get("commit"), "tried": before.get("tried"), "tries": before.get("tries", 0),
             "file": before.get("file"), "sha256": before.get("sha256")}
    if key in build:
        # if it could not be built, the last one that worked stays
        entry.update(tried=w["commit"], tries=1 + (entry["tries"] if entry["tried"] == w["commit"] else 0))
        built = Path(f"artifacts/llc-{w['processor']}-{w['version']}/llc.xz")
        if built.exists():
            entry.update(commit=w["commit"], file=f"llc-{w['processor']}-{w['version']}-{w['commit'][:9]}.xz", sha256=hashlib.sha256(built.read_bytes()).hexdigest())
            shutil.copy(built, entry["file"]); new.append(entry["file"])
    index.append(entry)
json.dump(index, open("index.json", "w"), indent=1)

def row(e):
    commit = f"[{e['commit'][:9]}](https://github.com/{OPENVADL}/commit/{e['commit']})" if e["commit"] else "none"
    failed = f"{e['tried'][:9]} could not be built" if e["tried"] and e["tried"] != e["commit"] else ""
    return f"| {e['title'].replace('|', '/')} | {e['processor']} | {commit} | {failed} |"
Path("notes.md").write_text("The `llc` that OpenVADL generates, for x86-64 Linux with glibc 2.39 or newer. Built automatically, not by the OpenVADL project.\n\n"
    "| Version | Processor | Commit | |\n|---|---|---|---|\n" + "\n".join(map(row, index)) + "\n")

if not release_exists():
    gh("release", "create", RELEASE, "--repo", HERE, "--title", "Current builds", "--notes-file", "notes.md")
# first the compilers, then the list, then the old files: so the list never names a file that is not there
if new: gh("release", "upload", RELEASE, *new, "--repo", HERE, "--clobber")
gh("release", "upload", RELEASE, "index.json", "--repo", HERE, "--clobber")
gh("release", "edit", RELEASE, "--repo", HERE, "--notes-file", "notes.md")
keep = {e["file"] for e in index} | {"index.json"}
for name in gh("release", "view", RELEASE, "--repo", HERE, "--json", "assets", "--jq", ".assets[].name").split():
    if name not in keep: gh("release", "delete-asset", RELEASE, name, "--repo", HERE, "--yes")
print(Path("notes.md").read_text())
