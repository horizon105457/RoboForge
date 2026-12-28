# SPDX-License-Identifier: GPL-3.0-or-later
"""Managed Fetcher calls under the workspace lock, inside the kas container."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time


# Retry transport failures, not access denials, unavailable refs or bad content.
CURL_RETRY = ["--connect-timeout", "15", "--retry", "2", "--retry-connrefused",
              "--retry-max-time", "120"]
_TRANSIENT = re.compile(
    r"curl (?:6|7|16|18|28|52|55|56|92)\b|could not resolve host|failed to connect to "
    r"|connection (?:reset|timed out)|unexpected disconnect while reading"
    r"|returned error: (?:408|429|500|502|503|504)\b", re.I)


def git_transport(args, **kwargs):
    """Run an HTTPS Git transfer without exposing remote response text."""
    cmd = ["git", "-c", "gc.autoDetach=false", "-c", "http.followRedirects=false",
           "-c", "http.version=HTTP/1.1", "-c", "http.lowSpeedLimit=1024",
           "-c", "http.lowSpeedTime=90", *args]
    env = dict(kwargs.pop("env", os.environ), LC_ALL="C", GIT_TERMINAL_PROMPT="0")
    for attempt in range(3):
        result = subprocess.run(cmd, env=env, stderr=subprocess.PIPE, **kwargs)
        if (result.returncode not in (1, 128) or attempt == 2 or
                not _TRANSIENT.search(str(result.stderr))):
            result.check_returncode()
            return result
        print(f"Transient Git failure, retrying ({attempt + 1}/2)", file=sys.stderr)
        time.sleep(2 ** attempt)


def _asset_command(argv):
    # BitBake's wget backend appends verbose flags. Never log signed redirects.
    parser = argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument("-O", type=Path, required=True)
    parser.add_argument("-P", type=Path, required=True)
    parser.add_argument("-v", action="store_true")
    parser.add_argument("--progress", choices=["dot"])
    parser.add_argument("url")
    args = parser.parse_args(argv)
    if (args.O.parent != args.P or not args.O.name.endswith(".deb.tmp") or
            not re.fullmatch(r"https://api\.github\.com/repos/[A-Za-z0-9-]+/[A-Za-z0-9_.-]+/releases/assets/[0-9]+", args.url)):
        raise ValueError("unexpected release download request")
    return ["curl", "-q", "--config", "/run/rf/api", "--header", "Accept: application/octet-stream",
            "--proto", "=https", "--proto-redir", "=https", "--fail", "--silent",
            "--location", "--max-redirs", "3", *CURL_RETRY, "--max-time", "600",
            "--output", str(args.O), args.url]


def _head(mirror, branch):
    if not mirror.exists():
        return None
    if mirror.is_symlink() or not (mirror / "HEAD").is_file() or (mirror / "shallow").exists():
        raise ValueError(f"invalid or shallow Git mirror: {mirror}")
    git = ["git", "--git-dir", str(mirror)]
    ref = "refs/heads/" + branch
    result = subprocess.run(git + ["show-ref", "--verify", "--quiet", ref])
    if result.returncode == 1:
        return None
    result.check_returncode()
    return subprocess.check_output(git + ["rev-parse", "--verify", ref], text=True).strip()


def _publish_git(mirror, candidate, branch):
    if not mirror.exists():
        mirror.parent.mkdir(parents=True, exist_ok=True)
        candidate.rename(mirror)
        return
    # Do not inherit the mirror's forced refspec or update unrelated branches.
    ref = "refs/heads/" + branch
    subprocess.run(["git", "-c", "core.hooksPath=/dev/null", "-c", "gc.auto=0",
                    "--git-dir", str(mirror), "fetch", "--atomic", "--no-tags",
                    "--no-write-fetch-head", "--refmap=", str(candidate), f"{ref}:{ref}"], check=True)


class NativeFetch:
    def __init__(self, data):
        self.data = data
        self.downloads = Path(data.getVar("DL_DIR"))
        if self.downloads.is_symlink():
            raise ValueError("unsafe download directory")

    def _fetch(self, uri, *, revision=None, pin=None, stage=None):
        import bb.fetch2
        d = bb.data.createCopy(self.data)
        d.setVar("PN", "roboforge-prepare")
        d.setVar("HOME", "/run/rf")
        d.setVar("SRC_URI", uri)
        d.setVar("PREMIRRORS", "")
        d.setVar("MIRRORS", "")
        d.setVar("BB_NO_NETWORK", "1" if stage is None else "0")
        if stage is not None:
            d.setVar("DL_DIR", str(stage))
            d.setVar("GITDIR", str(stage / "git"))
        if pin:
            d.setVarFlag("SRC_URI", "sha256sum", pin["sha256"])
            d.setVar("FETCHCMD_wget", "python3 -B /work/scripts/native_fetch.py")
        else:
            # A full SHA prevents revision lookup when only resolving localpath.
            d.setVar("SRCREV", revision or "0" * 40)
            d.setVar("FETCHCMD_git", "python3 -B /work/scripts/native_fetch.py --git")
        return bb.fetch2.Fetch([uri], d, cache=False)

    def _mirror(self, uri):
        path = Path(self._fetch(uri).localpath(uri))
        if (path.parent.parent != self.downloads or path.parent.is_symlink() or
                path.is_symlink() or Path(str(path) + ".done").is_symlink()):
            raise ValueError("unsafe Git cache")
        return path

    @staticmethod
    def _uri(repo, branch):
        return f"git://github.com/{repo}.git;protocol=https;branch={branch};destsuffix=source;lfs=0"

    def local_git(self, repo, branch, commit):
        from scripts.modules import check_tree
        mirror = self._mirror(self._uri(repo, branch))
        head = _head(mirror, branch)
        if not head:
            return None
        git = ["git", "--git-dir", str(mirror)]
        if commit and commit != head:
            obj = subprocess.check_output(git + ["cat-file", "--batch-check=%(objecttype)"],
                                          input=commit + "\n", text=True).strip()
            if obj == commit + " missing":
                return None
            if obj != "commit":
                raise ValueError(f"{repo}: expected a commit")
            result = subprocess.run(git + ["merge-base", "--is-ancestor", commit, head])
            if result.returncode == 1:
                return None
            result.check_returncode()
        check_tree(git, commit or head)
        return commit or head

    @staticmethod
    def preview_git(repo, branch, commit):
        if commit:
            return commit
        ref = "refs/heads/" + branch
        output = git_transport(
            ["ls-remote", "--exit-code", f"https://github.com/{repo}.git", ref],
            env=dict(os.environ, HOME="/run/rf"), stdout=subprocess.PIPE, text=True).stdout
        sha, found = output.split()
        if found != ref or not re.fullmatch("[a-f0-9]{40}", sha):
            raise ValueError(f"{repo}: unexpected Git reference")
        return sha

    def fetch_git(self, repo, branch, commit):
        from scripts.modules import validate_source
        uri = self._uri(repo, branch)
        mirror = self._mirror(uri)
        previous = _head(mirror, branch)
        head = self.preview_git(repo, branch, None)
        if head == previous:
            validate_source(["git", "--git-dir", str(mirror)], head, commit)
            return commit or head
        with tempfile.TemporaryDirectory(dir=self.downloads) as tmp:
            fetch = self._fetch(uri, revision=head, stage=Path(tmp))
            fetch.download()
            candidate = Path(fetch.localpath(uri))
            if _head(candidate, branch) != head:
                raise ValueError(f"{repo}: branch changed while fetching")
            validate_source(["git", "--git-dir", str(candidate)], head, commit)
            _publish_git(mirror, candidate, branch)
        return commit or head

    def verify_deb(self, path, name, pin):
        import bb.fetch2
        from scripts.modules import filename, verify_identity
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"{name}: unsafe or missing release")
        uri = f"https://github.com/{pin['github']}/releases/download/v{pin['version']}/{filename(name, pin)}"
        fetch = self._fetch(uri, pin=pin)
        bb.fetch2.verify_checksum(fetch.ud[uri], fetch.d, localpath=str(path))
        verify_identity(path, name, pin)

    def fetch_deb(self, name, pin, asset_url):
        from scripts.modules import filename, verify_identity
        prefix = f"https://api.github.com/repos/{pin['github']}/releases/assets/"
        if not re.fullmatch(re.escape(prefix) + "[0-9]+", asset_url):
            raise ValueError(f"{name}: unexpected asset origin")
        dest = self.downloads / filename(name, pin)
        receipt = dest.with_suffix(".deb.json")
        stamp = dest.with_suffix(".deb.done")
        if any(p.is_symlink() or (p.exists() and not p.is_file()) for p in (dest, receipt, stamp)):
            raise ValueError(f"{name}: unsafe release cache")
        if receipt.exists() and json.loads(receipt.read_text()) != pin:
            raise ValueError(f"{name}: conflicting release identity")
        uri = f"{asset_url};downloadfilename={dest.name}"
        with tempfile.TemporaryDirectory(dir=self.downloads) as tmp:
            stage = Path(tmp)
            fetch = self._fetch(uri, pin=pin, stage=stage)
            candidate = stage / dest.name
            if dest.exists():
                self.verify_deb(dest, name, pin)
                if not stamp.exists():
                    # Recreate only the stamp after an interrupted publication.
                    os.link(dest, candidate)
                    fetch.ud[uri].method.update_donestamp(fetch.ud[uri], fetch.d)
            else:
                fetch.download()
                verify_identity(candidate, name, pin)
                os.link(candidate, dest)
            if not stamp.exists():
                os.link(fetch.ud[uri].donestamp, stamp)
            # Selection sees the release only once its identity is published.
            if not receipt.exists():
                record = stage / receipt.name
                record.write_text(json.dumps(pin, sort_keys=True) + "\n")
                os.link(record, receipt)


if __name__ == "__main__":
    if sys.argv[1:2] == ["--git"]:
        # BitBake also uses FETCHCMD_git for local operations such as rev-parse.
        if sys.argv[2] not in ("clone", "fetch", "ls-remote"):
            os.execvp("git", ["git", *sys.argv[2:]])
        try:
            git_transport(sys.argv[2:])
        except subprocess.CalledProcessError as exc:
            sys.exit(exc.returncode)
    else:
        os.execvp("curl", _asset_command(sys.argv[1:]))
