"""Exercise the local checkout in disposable Docker Linux containers."""

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[1]
CASES = {
    "debian-root": ("debian:bookworm-slim", "root"),
    "fedora-root": ("fedora:43", "root"),
    "debian-no-sudo": ("debian:bookworm-slim", "no-sudo"),
    "debian-passwordless": ("debian:bookworm-slim", "passwordless"),
}
CONTAINER_TEST = r"""
export TERM=dumb
export DEBIAN_FRONTEND=noninteractive
export GIT_CONFIG_COUNT=2
export GIT_CONFIG_KEY_0=url.file:///fixture.insteadOf
export GIT_CONFIG_VALUE_0=https://github.com/hshankar/dotfiles.git
export GIT_CONFIG_KEY_1=safe.directory
export GIT_CONFIG_VALUE_1=/fixture

cat > /tmp/check-dotfiles <<'SH'
set -e -o pipefail
cd "$HOME"
export GIT_NAME="Integration Test" GIT_EMAIL="integration@example.org"
if [ "$1" = no-sudo ]; then
    cat /fixture/install.sh | /bin/bash
else
    /bin/bash /fixture/install.sh </dev/null
fi
test "$(git config --global --get user.email)" = "$GIT_EMAIL"
test -L "$HOME/.zshrc"
test -f "$HOME/.config/git/ignore"
test -f "$HOME/.vim/colors/solarized.vim"
test -f "$HOME/.oh-my-zsh/custom/themes/hshankar.zsh-theme"
zsh -lic '[[ $ZSH_THEME == hshankar ]] && (( $+functions[git_current_branch] ))'
if [ "$1" = no-sudo ]; then
    test -z "$(command -v sudo)"
    test -z "$(command -v stow)"
else
    command -v stow
fi
# Bare make should rerun the Linux installation without replacing its links.
make -C "$HOME/.dotfiles"
test -L "$HOME/.zshrc"
SH

case "$1" in
    root)
        test -z "$(command -v zsh)"
        test -z "$(command -v make)"
        if [ -f /etc/debian_version ]; then
            test -z "$(command -v sudo)"
        fi
        /bin/bash /tmp/check-dotfiles root
        ;;
    no-sudo|passwordless)
        apt-get update -qq
        if [ "$1" = no-sudo ]; then
            apt-get install -y --no-install-recommends ca-certificates git curl make zsh
        else
            apt-get install -y --no-install-recommends ca-certificates sudo
        fi
        useradd -m tester
        if [ "$1" = passwordless ]; then
            printf 'tester ALL=(ALL) NOPASSWD: ALL\n' > /etc/sudoers.d/dotfiles-test
            chmod 440 /etc/sudoers.d/dotfiles-test
            runuser -u tester -- sudo -n true
        fi
        runuser -u tester -- /bin/bash /tmp/check-dotfiles "$1"
        ;;
esac
"""


def snapshot(path):
    files = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT)
    for name in filter(None, files.split(b"\0")):
        relative = Path(os.fsdecode(name))
        source = ROOT / relative
        if not source.exists() and not source.is_symlink():
            continue
        dest = path / relative
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, dest, follow_symlinks=False)
    git = ["git", "-C", str(path)]
    subprocess.run(git + ["init", "-q", "-b", "main", "--template="], check=True)
    subprocess.run(git + ["add", "-f", "-A"], check=True)
    subprocess.run(
        git + ["-c", "user.name=Smoke test", "-c", "user.email=smoke@example.org",
               "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null",
               "commit", "-qm", "Smoke-test snapshot"],
        check=True,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cases", nargs="*", metavar="CASE",
                        help="run selected cases: " + ", ".join(CASES))
    args = parser.parse_args()
    cases = args.cases or CASES
    for case in cases:
        if case not in CASES:
            parser.error(f"unknown case: {case}")

    with tempfile.TemporaryDirectory(prefix="dotfiles-docker-") as temp:
        fixture = Path(temp)
        fixture.chmod(0o755)
        snapshot(fixture)
        for case in cases:
            image, profile = CASES[case]
            print(f"Running {case} ({image})", flush=True)
            result = subprocess.run(
                ["docker", "run", "--rm", "--mount",
                 f"type=bind,source={fixture},target=/fixture,readonly",
                 image, "/bin/bash", "-ec", CONTAINER_TEST, "smoke-test", profile],
            )
            if result.returncode:
                raise SystemExit(f"Failed {case} (exit {result.returncode})")
            print(f"Passed {case}", flush=True)


if __name__ == "__main__":
    main()
