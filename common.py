import json, os, subprocess

OPENVADL = "OpenVADL/openvadl"
HERE = os.environ.get("GITHUB_REPOSITORY", "miDeb/openvadl-compilers")
RELEASE = "builds"
PROCESSORS = ("riscv64", "aarch64")

def gh(*args):
    p = subprocess.run(["gh", *args], capture_output=True, text=True)
    if p.returncode: raise SystemExit(f"gh {' '.join(args)}\n{p.stderr}")
    return p.stdout

def release_exists(): return RELEASE in gh("release", "list", "--repo", HERE, "--json", "tagName", "--jq", ".[].tagName").split()

def published():
    """index.json of the release, or an empty list before the first build"""
    if not release_exists(): return []
    gh("release", "download", RELEASE, "--repo", HERE, "--pattern", "index.json", "--output", "old-index.json", "--clobber")
    return json.load(open("old-index.json"))
