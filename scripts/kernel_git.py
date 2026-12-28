# SPDX-License-Identifier: GPL-3.0-or-later
"""Narrow network transfers for the pinned BitBake Git fetcher only."""
import os
import subprocess
import sys

from native_fetch import git_transport


def main(branch, revision, args):
    # The pinned fetcher asks for an all-ref mirror on a cold cache, even
    # with BB_GIT_SHALLOW. Keep its locking, network checks and unpack path.
    if args[:3] == ["clone", "--bare", "--mirror"] and len(args) == 6:
        git_transport(["clone", "--bare", "--single-branch", "--no-tags",
                       "--depth=1", "--branch", branch, *args[3:]])
        return
    if args[:3] == ["fetch", "-f", "--progress"] and args[4:] == [
            "refs/heads/*:refs/heads/*", "refs/tags/*:refs/tags/*"]:
        # The branch may have advanced since SRCREV was locked. Deepen
        # only this branch, never substituting a new tip for the pin.
        ref = "refs/heads/" + branch
        shallow = subprocess.check_output(
            ["git", "rev-parse", "--is-shallow-repository"], text=True).strip() == "true"
        for depth in (64, 1024) if shallow else (None,):
            options = [f"--depth={depth}"] if depth else []
            git_transport(["fetch", "--no-tags", "--progress", *options, args[3], f"+{ref}:{ref}"])
            if subprocess.run(["git", "merge-base", "--is-ancestor", revision, ref],
                              stderr=subprocess.DEVNULL).returncode == 0:
                return
        sys.exit(f"Kernel {revision} not found on {branch} within fetch depth. See docs/rockchip.md.")
    # BitBake also uses FETCHCMD_git for local checks, clones and checkout.
    os.execvp("git", ["git", "-c", "gc.autoDetach=false", "-c", "core.pager=cat",
                      "-c", "safe.bareRepository=all", *args])


if __name__ == "__main__":
    try:
        main(sys.argv[1], sys.argv[2], sys.argv[3:])
    except subprocess.CalledProcessError as error:
        sys.exit(error.returncode)
