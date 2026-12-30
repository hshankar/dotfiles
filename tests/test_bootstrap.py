import os
from pathlib import Path
import pty
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]


class BootstrapTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.bin = self.home / "bin"
        self.bin.mkdir()
        self.log = self.home / "calls"
        self.log.touch()
        self.env = {
            "HOME": str(self.home),
            "PATH": str(self.bin),
            "OSTYPE": "linux-gnu",
            "SHELL": str(self.bin / "zsh"),
            "USER": "tester",
            "GIT_NAME": "Test User",
            "GIT_EMAIL": "test@example.org",
            "CALLS": str(self.log),
        }
        config = self.home / ".dotfiles/install"
        config.mkdir(parents=True)
        shutil.copy(ROOT / "install/gitconfig.template", config)
        for name in ("cp", "grep", "mkdir", "rm", "sed"):
            (self.bin / name).symlink_to(shutil.which(name))
        self.tool("git", 'if [ "$1" = status ]; then echo " M local"; fi')
        self.tool("curl", "exit 0")
        self.tool("zsh", "exit 0")
        self.tool("make", """echo "make $*" >> "$CALLS"
mkdir -p "$HOME/.oh-my-zsh/custom/themes" "$HOME/.dotfiles/runcom"
: > "$HOME/.oh-my-zsh/oh-my-zsh.sh"
: > "$HOME/.oh-my-zsh/custom/themes/hshankar.zsh-theme"
: > "$HOME/.dotfiles/runcom/.zshrc"
/bin/ln -s "$HOME/.dotfiles/runcom/.zshrc" "$HOME/.zshrc"
""")
        for name in ("apt-get", "dnf"):
            self.tool(name, f"""echo "{name} $*" >> "$CALLS"
if [ "$1" = install ]; then
    shift 2
    for package do
        if [ "$package" = make ]; then
            /bin/cp "$HOME/mock-make" "$HOME/bin/make"
        fi
    done
fi""")

    def tool(self, name, body):
        path = self.bin / name
        path.write_text("#!/bin/sh\n" + body + "\n")
        path.chmod(0o755)

    def run_installer(self, terminal=False):
        args = ["/bin/bash", str(ROOT / "install.sh")]
        if terminal:
            master, slave = pty.openpty()
            try:
                return subprocess.run(
                    args, env=self.env, stdin=slave, capture_output=True,
                    text=True, timeout=15,
                )
            finally:
                os.close(slave)
                os.close(master)
        return subprocess.run(
            args, env=self.env, stdin=subprocess.DEVNULL, capture_output=True,
            text=True, timeout=15,
        )

    def sudo(self, password_required):
        self.tool("sudo", f"""echo "sudo $*" >> "$CALLS"
case "$1" in
    -v) test -t 0; exit ;;
    -n) shift; if [ "$1" = true ]; then exit {int(password_required)}; fi ;;
esac
exec "$@"
""")

    def test_preprovisioned_without_stow_does_not_need_sudo(self):
        result = self.run_installer()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.log.read_text().splitlines(), ["make all"])

    def test_successful_make_without_a_usable_shell_is_not_success(self):
        self.tool("make", "exit 0")
        result = self.run_installer()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Shell setup is incomplete", result.stdout)
        self.assertFalse((self.home / ".config/git/config").exists())

    @unittest.skipIf(os.geteuid() == 0, "sudo paths require a non-root caller")
    def test_password_prompt_only_with_terminal(self):
        self.sudo(password_required=True)
        (self.bin / "make").rename(self.home / "mock-make")
        result = self.run_installer()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Missing required tools: make", result.stdout)
        self.assertEqual(self.log.read_text().splitlines(), ["sudo -n true"])
        self.log.write_text("")

        result = self.run_installer(terminal=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.log.read_text().splitlines(), [
            "sudo -n true", "sudo -v", "sudo apt-get update", "apt-get update",
            "sudo apt-get install -y make", "apt-get install -y make",
            "sudo apt-get install -y stow", "apt-get install -y stow",
            "make all",
        ])

    @unittest.skipIf(os.geteuid() == 0, "sudo paths require a non-root caller")
    def test_passwordless_rpm_provisions_without_prompt(self):
        self.sudo(password_required=False)
        (self.bin / "apt-get").unlink()
        (self.bin / "make").rename(self.home / "mock-make")
        result = self.run_installer()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.log.read_text().splitlines(), [
            "sudo -n true", "sudo -n dnf install -y make", "dnf install -y make",
            "sudo -n dnf install -y stow", "dnf install -y stow",
            "make all",
        ])

    @unittest.skipUnless(os.geteuid() == 0, "direct provisioning requires root")
    def test_root_provisions_without_sudo(self):
        (self.bin / "make").rename(self.home / "mock-make")
        result = self.run_installer()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.log.read_text().splitlines(), [
            "apt-get update", "apt-get install -y make", "apt-get install -y stow",
            "make all",
        ])


if __name__ == "__main__":
    unittest.main()
