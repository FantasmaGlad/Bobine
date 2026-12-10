#!/usr/bin/env python3
"""Monotonic guard of the rolling channels: refuses to publish a build older than the published one."""
import argparse
import os
import subprocess
import sys


def git(*args):
    return subprocess.run(["git", *args], capture_output=True, text=True, timeout=60)


def resolve(ref):
    result = git("rev-parse", "--verify", "--quiet", ref + "^{commit}")
    return result.stdout.strip() if result.returncode == 0 else None


def is_ancestor(older, newer):
    return git("merge-base", "--is-ancestor", older, newer).returncode == 0


def decide(sha, tip, published, event, attempt, ancestor):
    """Renvoie (publier, raison)."""
    if tip is not None and sha != tip:
        return False, f"{sha[:7]} is no longer the head of the branch ({tip[:7]}): a newer run publishes"
    if published is not None and sha != published and ancestor(sha, published):
        if event == "workflow_dispatch" and attempt == 1:
            return True, f"deliberate return from {published[:7]} to {sha[:7]} (manual run)"
        return False, f"{sha[:7]} is older than the published build ({published[:7]}): rerun of an old run refused"
    return True, "build newer than or equal to the published build"


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--tag", required=True)
    parser.add_argument("--sha", required=True)
    parser.add_argument("--event", required=True)
    parser.add_argument("--attempt", type=int, default=1)
    parser.add_argument("--require-tip", metavar="REF")
    args = parser.parse_args(argv)

    sha = resolve(args.sha)
    if sha is None:
        print(f"::error::Commit {args.sha} not found.")
        return 2
    tip = None
    if args.require_tip:
        tip = resolve(args.require_tip)
        if tip is None:
            print(f"::error::Ref {args.require_tip} not found: no blind publication.")
            return 2
    published = resolve("refs/tags/" + args.tag)
    publish, reason = decide(sha, tip, published, args.event, args.attempt, is_ancestor)
    print(("::notice::" if publish else "::warning::") + f"Channel {args.tag}: {'publication' if publish else 'publication refused'} ({reason}).")
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
            output.write(f"publish={'true' if publish else 'false'}\nreason={reason}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
