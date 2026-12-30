import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
HAS_STOW = bool(shutil.which("stow"))


class LinkHomeTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="dotfiles home ")
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.config = self.home / "custom config"

    def make(self, target, success=True):
        result = subprocess.run(
            ["make", target], cwd=ROOT, capture_output=True, text=True,
            env=dict(os.environ, HOME=str(self.home), XDG_CONFIG_HOME=str(self.config)),
        )
        self.assertEqual(result.returncode == 0, success, result.stdout + result.stderr)
        return result

    def check_roundtrip(self, target):
        zshrc = self.home / ".zshrc"
        zshrc.write_text("original zsh configuration")
        git_ignore = self.config / "git/ignore"
        git_ignore.parent.mkdir(parents=True)
        git_ignore.symlink_to("old-missing-ignore")
        colors = self.home / ".vim/colors"
        colors.parent.mkdir()
        colors.write_text("not a directory")
        theme = self.home / ".oh-my-zsh/custom/themes/hshankar.zsh-theme"

        self.make(target)
        self.make(target)
        for path, source in (
            (zshrc, "runcom/.zshrc"), (git_ignore, "config/git/ignore"),
            (theme, "oh-my-zsh/themes/hshankar.zsh-theme"),
            (colors / "solarized.vim", "vim/colors/solarized.vim"),
        ):
            self.assertTrue(path.is_symlink())
            self.assertEqual(path.resolve(), ROOT / source)
        self.assertEqual(len(list(self.home.glob(".zshrc.bak.*"))), 1)

        self.make("unlink")
        self.make("unlink")
        self.assertEqual(zshrc.read_text(), "original zsh configuration")
        self.assertEqual(os.readlink(git_ignore), "old-missing-ignore")
        self.assertEqual(colors.read_text(), "not a directory")
        self.assertFalse(theme.is_symlink())

    def test_manual_links_share_backup_and_restore_policy(self):
        self.check_roundtrip("link-no-stow")

    @unittest.skipUnless(HAS_STOW, "Stow is not installed")
    def test_stow_links_share_backup_and_restore_policy(self):
        self.check_roundtrip("link")

    @unittest.skipUnless(HAS_STOW, "Stow is not installed")
    def test_switch_from_manual_to_stow(self):
        self.make("link-no-stow")
        zshrc = self.home / ".zshrc"
        zshrc.unlink()
        zshrc.symlink_to(ROOT / "runcom/.zshrc")
        self.make("link")
        self.make("unlink")
        self.assertFalse(zshrc.is_symlink())

    def test_unlink_handles_legacy_fold_without_touching_user_files(self):
        self.make("link-no-stow")
        theme_dir = self.home / ".oh-my-zsh/custom/themes"
        (theme_dir / "hshankar.zsh-theme").unlink()
        theme_dir.rmdir()
        theme_dir.symlink_to(ROOT / "oh-my-zsh/themes", target_is_directory=True)
        zshrc = self.home / ".zshrc"
        zshrc.unlink()
        zshrc.write_text("user replacement")
        self.make("unlink")
        self.assertFalse(theme_dir.is_symlink())
        self.assertTrue((ROOT / "oh-my-zsh/themes/hshankar.zsh-theme").is_file())
        self.assertEqual(zshrc.read_text(), "user replacement")

    def test_link_does_not_replace_a_directory_at_a_file_destination(self):
        zshrc = self.home / ".zshrc"
        zshrc.mkdir()
        (zshrc / "keep").touch()
        result = self.make("link-no-stow", success=False)
        self.assertIn("destination is a directory", result.stderr)
        self.assertTrue((zshrc / "keep").is_file())

    def test_bare_make_reports_missing_zsh_before_setup(self):
        bin_dir = self.home / "bin"
        bin_dir.mkdir()
        for tool in ("git", "curl"):
            (bin_dir / tool).symlink_to(shutil.which(tool))
        result = subprocess.run(
            [shutil.which("make"), "OS=linux", f"HOMEBREW_PREFIX={self.home}"],
            cwd=ROOT, capture_output=True, text=True,
            env=dict(os.environ, HOME=str(self.home), PATH=str(bin_dir)),
        )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("zsh is required", result.stderr)
        self.assertFalse((self.home / ".oh-my-zsh").exists())


if __name__ == "__main__":
    unittest.main()
