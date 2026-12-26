"""Compares OpenVADL's master and its open pull requests with what is published.

Writes wanted.json (all compilers there should be) and prints what has to be built, for the workflow."""
import json, os, re, sys
from common import OPENVADL, PROCESSORS, gh, published

# Only pull requests that change the compiler generator
GENERATOR = re.compile(r"vadl/main/.*/(lcb|gcb)/")

def versions():
    yield "master", "master", gh("api", f"repos/{OPENVADL}/commits/master", "--jq", ".sha").strip()
    lines = gh("api", "--paginate", f"repos/{OPENVADL}/pulls?state=open&per_page=100", "--jq", ".[] | {number, title, sha: .head.sha, repo: .head.repo.full_name} | @json")
    for p in map(json.loads, lines.splitlines()):
        # Not from forks: these compilers run on other people's computers, so only people who may write to OpenVADL
        if p["repo"] != OPENVADL: continue
        files = gh("api", "--paginate", f"repos/{OPENVADL}/pulls/{p['number']}/files?per_page=100", "--jq", ".[].filename")
        if any(GENERATOR.match(f) for f in files.splitlines()): yield f"pr-{p['number']}", f"PR {p['number']} {p['title'].replace('@', '')}", p["sha"]

wanted = [dict(version=v, title=t, commit=c, processor=p) for v, t, c in versions() for p in PROCESSORS]
json.dump(wanted, open("wanted.json", "w"), indent=1)

old = {(e["version"], e["processor"]): e for e in published()}
only, again = os.environ.get("ONLY"), os.environ.get("AGAIN") == "true"
def missing(w):
    e = old.get((w["version"], w["processor"]), {})
    if e.get("commit") == w["commit"]: return False
    return again or e.get("tried") != w["commit"] or e.get("tries", 0) < 3  # a failed build gets three chances
build = [dict(version=w["version"], processor=w["processor"], commit=w["commit"]) for w in wanted if missing(w) and only in (None, "", w["version"])]
same = {(k, e["title"]) for k, e in old.items()} == {((w["version"], w["processor"]), w["title"]) for w in wanted}
print("build=" + json.dumps(build))
print("changed=" + json.dumps(bool(build) or not same))
print("\n".join(f"{w['version']:9} {w['processor']} {w['commit'][:9]} {'build' if w in [ {**b, 'title': w['title']} for b in build] else ''}  {w['title']}" for w in wanted), file=sys.stderr)
