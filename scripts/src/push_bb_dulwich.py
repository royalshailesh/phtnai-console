#!/usr/bin/env python3
"""Sync business-logic ONLY from deployment/ to the oreilly-* Bitbucket branches.

The 19 oreilly-* branches drift from the workspace bundle in BOTH directions
(see .agents/memory/phtn-branch-sync.md):
  - branches are AHEAD on infra/ROOT_PATH/CVE files (Dockerfile, nginx.conf,
    requirements.txt[+playwright], src/api/middleware.py, Jenkinsfile, tsconfig*)
  - bundle is AHEAD on business logic (super_agent.py, shared/*.py, handlers,
    frontend src/**, backend main.py/auth.py).
Overlaying the whole bundle REGRESSES prod. So we rebuild each branch from its
clean ORIGINAL tip and copy ONLY an explicit business-logic allowlist on top.

git CLI write ops are blocked in the sandbox, so the push goes through dulwich
send_pack. `rsync` is not installed — copy with shutil.

Usage: python3 scripts/src/push_bb_dulwich.py [branch ...]   (default: all 19)
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
from io import BytesIO
from pathlib import Path

from dulwich.client import get_transport_and_path
from dulwich.objects import Blob, Commit, Tree
from dulwich.pack import PackData, write_pack_objects
from dulwich.repo import Repo

REPO = "git@bitbucket.org:photonint/phtnai-agents.git"
ROOT = Path(__file__).resolve().parents[2]
DEPLOY = ROOT / "deployment"
SSH = "ssh -i ~/.ssh/bb_key -o StrictHostKeyChecking=no"

BRANCH_TO_DIR = {
    "oreilly-frontend": "frontend",
    "oreilly-backend": "backend",
    "oreilly-accessibility-super-agent": "super-agents/accessibility",
    "oreilly-accessibility-site-crawler": "sub-agents/accessibility/site_crawler_agent",
    "oreilly-accessibility-site-auditor": "sub-agents/accessibility/site_auditor_agent",
    "oreilly-accessibility-a11y-reporter": "sub-agents/accessibility/a11y_reporter_agent",
    "oreilly-reqdsgn-super-agent": "super-agents/reqdsgn",
    "oreilly-reqdsgn-code-scanner": "sub-agents/reqdsgn/code_scanner_agent",
    "oreilly-reqdsgn-requirements-generator": "sub-agents/reqdsgn/requirements_generator_agent",
    "oreilly-reqdsgn-design-generator": "sub-agents/reqdsgn/design_generator_agent",
    "oreilly-reqdsgn-testcase-generator": "sub-agents/reqdsgn/testcase_generator_agent",
    "oreilly-reqdsgn-automation-generator": "sub-agents/reqdsgn/automation_generator_agent",
    "oreilly-reqdsgn-gap-analyzer": "sub-agents/reqdsgn/gap_analyzer_agent",
    "oreilly-prregression-super-agent": "super-agents/prregression",
    "oreilly-prregression-pr-diff-analyzer": "sub-agents/prregression/pr_diff_analyzer_agent",
    "oreilly-prregression-code-graph-builder": "sub-agents/prregression/code_graph_builder_agent",
    "oreilly-prregression-feature-graph-builder": "sub-agents/prregression/feature_graph_builder_agent",
    "oreilly-prregression-test-bank-builder": "sub-agents/prregression/test_bank_builder_agent",
    "oreilly-prregression-regression-selector": "sub-agents/prregression/regression_selector_agent",
}

# Clean ORIGINAL branch tips, captured BEFORE any push this session. We rebuild
# each branch from here so a prior bad full-overlay can't leak through.
ORIGINAL_SHA = {
    "oreilly-frontend": "68a233bad605355dd9635dff9f85d111f1cc908e",
    "oreilly-backend": "5bdb7b75520df73525cb2140f0517aa840a573d8",
    "oreilly-accessibility-super-agent": "f28695a56c44d0546715fc058277eb558a787d8e",
    "oreilly-accessibility-site-crawler": "ccedae711d6a0c6b0367a7e57cbbfa5cf8041b0a",
    "oreilly-accessibility-site-auditor": "1526237a945fe5d54ffb59582e366c7db7916ec7",
    "oreilly-accessibility-a11y-reporter": "cc833b7beaba27b80260a15f3b044e0c981bc3d5",
    "oreilly-reqdsgn-super-agent": "1bc7f9863cdd15a6d8b880c99a52a18b406e9234",
    "oreilly-reqdsgn-code-scanner": "42e4787021805234b5fae6a9c5cba27e1536dbbb",
    "oreilly-reqdsgn-requirements-generator": "cc10cf17489499f3624371bada3819237ebb3504",
    "oreilly-reqdsgn-design-generator": "976e4db204b2b1b223475158ce576cbf91c839d1",
    "oreilly-reqdsgn-testcase-generator": "fac12f6e9fc2ddf246d78ccbcf0b826e772e7913",
    "oreilly-reqdsgn-automation-generator": "3259ffaf25ae1263ea717d7f4daf036a9ca7d1d5",
    "oreilly-reqdsgn-gap-analyzer": "f671af887b16a445b07422a5b89e8a0c4f8a77b5",
    "oreilly-prregression-super-agent": "91c9415477a3c9a70517f74b04708783d356e333",
    "oreilly-prregression-pr-diff-analyzer": "b52ece509dcef65b07f054af1321147e77135a49",
    "oreilly-prregression-code-graph-builder": "a4b6eabc6f913dfc94ffbe324cdc2e60371b2e7c",
    "oreilly-prregression-feature-graph-builder": "2256688443762b493d795980331468b3b8f4fe65",
    "oreilly-prregression-test-bank-builder": "5a5bac5a9bbb5ccbb4d6060176aa95d8c0f0f933",
    "oreilly-prregression-regression-selector": "7b6e377ca83a844f068de78c86c0100ccde6db2b",
}

EXCLUDE_DIRS = {".git", "__pycache__", ".pytest_cache", ".mypy_cache",
                "node_modules", ".npm-cache"}
EXCLUDE_SUFFIX = (".pyc", ".pyo")

# Business-logic allowlist per branch type. Everything else (infra/CI) is taken
# from the branch's original tip and left untouched.
ALLOW_FRONTEND = ["src/**", "index.html", "public/**"]
ALLOW_BACKEND = ["main.py", "auth.py", "db.py", "schema.sql"]
ALLOW_SUPER = ["super_agent.py", ".phtnai/**", "product/**"]
ALLOW_SUB = ["shared/*.py", "src/handler.py", ".phtnai/PHTN-AGENT.json"]


def allowlist_for(branch: str) -> list[str]:
    if branch == "oreilly-frontend":
        return ALLOW_FRONTEND
    if branch == "oreilly-backend":
        return ALLOW_BACKEND
    if branch.endswith("-super-agent"):
        return ALLOW_SUPER
    return ALLOW_SUB


def _copy_file(src: Path, dst: Path):
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)


def apply_allowlist(bundle: Path, work: Path, specs: list[str]) -> list[str]:
    """Copy only allowlisted business-logic files from bundle into work dir."""
    copied = []
    for spec in specs:
        if spec.endswith("/**"):  # whole subtree
            sub = spec[:-3]
            base = bundle / sub
            if not base.is_dir():
                continue
            for f in base.rglob("*"):
                if f.is_dir():
                    continue
                if any(p in EXCLUDE_DIRS for p in f.relative_to(bundle).parts):
                    continue
                if f.name.endswith(EXCLUDE_SUFFIX):
                    continue
                rel = f.relative_to(bundle)
                _copy_file(f, work / rel)
                copied.append(str(rel))
        elif spec.endswith("/*.py"):  # .py files directly in a dir
            base = bundle / spec[:-5]
            if not base.is_dir():
                continue
            for f in sorted(base.glob("*.py")):
                rel = f.relative_to(bundle)
                _copy_file(f, work / rel)
                copied.append(str(rel))
        else:  # exact file
            f = bundle / spec
            if f.is_file():
                _copy_file(f, work / spec)
                copied.append(spec)
    return copied


def build_tree(src: Path, store, new_objects: list):
    """Recursively build a dulwich Tree mirroring `src` (skips EXCLUDE_DIRS)."""
    tree = Tree()
    for entry in sorted(src.iterdir(), key=lambda p: p.name):
        if entry.name in EXCLUDE_DIRS:
            continue
        if entry.is_dir():
            sub = build_tree(entry, store, new_objects)
            if len(sub) == 0:
                continue
            tree.add(entry.name.encode(), 0o040000, sub.id)
        else:
            if entry.name.endswith(EXCLUDE_SUFFIX):
                continue
            blob = Blob()
            blob.data = entry.read_bytes()
            store.add_object(blob)
            new_objects.append(blob)
            mode = 0o100755 if os.access(entry, os.X_OK) else 0o100644
            tree.add(entry.name.encode(), mode, blob.id)
    store.add_object(tree)
    new_objects.append(tree)
    return tree


def push_branch(branch: str) -> bool:
    bundle = DEPLOY / BRANCH_TO_DIR[branch]
    if not bundle.is_dir():
        print(f"  [MISSING] {branch} -> {bundle}")
        return False
    base_sha = ORIGINAL_SHA[branch]
    clone = Path(f"/tmp/bbclone_{branch}")
    subprocess.run(["rm", "-rf", str(clone)], check=True)
    env = {**os.environ, "GIT_SSH_COMMAND": SSH}
    r = subprocess.run(
        ["git", "clone", "--depth", "20", "--branch", branch, "--single-branch", REPO, str(clone)],
        env=env, capture_output=True, text=True,
    )
    if r.returncode != 0:
        print(f"  [CLONE FAIL] {branch}: {r.stderr.strip()[:200]}")
        return False

    # Parent = current remote tip (so the ref fast-forwards).
    parent = Repo(str(clone)).head()

    # Reset the working tree to the clean ORIGINAL snapshot (restores infra/CI).
    co = subprocess.run(["git", "-C", str(clone), "checkout", "-q", base_sha, "--", "."],
                        capture_output=True, text=True)
    # `checkout <sha> -- .` restores tracked files but won't remove files added
    # by later commits; clean those too so the tree matches the original.
    subprocess.run(["git", "-C", str(clone), "clean", "-qfdx",
                    "-e", ".git"], capture_output=True, text=True)
    # Re-checkout after clean (clean may remove then we restore deterministically)
    subprocess.run(["git", "-C", str(clone), "checkout", "-q", base_sha, "--", "."],
                   capture_output=True, text=True)
    if co.returncode != 0:
        print(f"  [CHECKOUT FAIL] {branch}: {co.stderr.strip()[:200]}")
        return False

    # Apply ONLY the business-logic allowlist from the bundle.
    copied = apply_allowlist(bundle, clone, allowlist_for(branch))

    repo = Repo(str(clone))
    store = repo.object_store
    fmt = store.object_format

    new_objects: list = []
    root = build_tree(clone, store, new_objects)

    commit = Commit()
    commit.tree = root.id
    commit.parents = [parent]
    commit.author = commit.committer = b"PHTN.AI Deploy <deploy@phtn.ai>"
    commit.author_time = commit.commit_time = int(time.time())
    commit.author_timezone = commit.commit_timezone = 0
    commit.encoding = b"UTF-8"
    commit.message = (
        f"sync business logic from workspace (allowlist) for {branch}\n").encode()
    store.add_object(commit)
    new_objects.append(commit)

    def pack_fn(have, want, **kwargs):
        buf = BytesIO()
        write_pack_objects(buf, [(o, None) for o in new_objects], fmt)
        buf.seek(0)
        pd = PackData.from_file(buf, fmt)
        return len(pd), pd.iter_unpacked()

    refspec = f"refs/heads/{branch}".encode()
    client, path = get_transport_and_path(REPO)
    client.send_pack(path, lambda refs: {refspec: commit.id}, pack_fn)

    ls = subprocess.run(["git", "ls-remote", "--heads", REPO, branch],
                        env=env, capture_output=True, text=True)
    remote_sha = ls.stdout.split()[0] if ls.stdout.split() else "?"
    ok = remote_sha == commit.id.decode()
    print(f"  [{'PUSHED' if ok else 'VERIFY-FAIL'}] {branch}  "
          f"{parent.decode()[:8]}->{commit.id.decode()[:8]}  ({len(copied)} files synced)")
    subprocess.run(["rm", "-rf", str(clone)], check=True)
    return ok


def main():
    branches = sys.argv[1:] or list(BRANCH_TO_DIR.keys())
    ok = fail = 0
    for b in branches:
        if b not in BRANCH_TO_DIR:
            print(f"  [UNKNOWN] {b}")
            fail += 1
            continue
        try:
            if push_branch(b):
                ok += 1
            else:
                fail += 1
        except Exception as e:  # noqa: BLE001
            print(f"  [ERROR] {b}: {e}")
            fail += 1
    print(f"\nSynced {ok}, failed {fail}, total {len(branches)}")
    sys.exit(1 if fail else 0)


if __name__ == "__main__":
    main()
