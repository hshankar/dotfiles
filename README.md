# Quick Setup

## One-line installation (recommended for new hosts):

```bash
curl -fsSL https://raw.githubusercontent.com/hshankar/dotfiles/main/install.sh -o /tmp/df-install.sh && bash /tmp/df-install.sh
```

> Note: download-then-run gives you the interactive prompts (git identity,
> sudo password, default shell). `curl … | bash` also works — it runs
> non-interactively with sensible defaults (identity left unset, sudo
> auto-detected, default shell unchanged with a hint printed). See
> [Automated/Non-Interactive Installation](#automatednon-interactive-installation).

## Manual installation:

1. Clone the repository:
```bash
git clone https://github.com/hshankar/dotfiles.git ~/.dotfiles
cd ~/.dotfiles
```

2. Run the installation:
```bash
make all
```

On Linux, this manual path expects `git`, `curl`, `make`, and `zsh` to be
installed. Use `bash install.sh` if the installer should provision missing
tools. Stow is optional.

## Installation Options

- `make all` - Full installation (default)
- `make minimal` - Only Oh My Zsh and config files
- `make packages-only` - Only Homebrew packages and apps
- `make config-only` - Only configuration files
- `make linux-no-sudo` - Linux installation without sudo (no package installs)
- `make unlink` - Remove managed links and restore backed-up files for either linking method

## What gets installed:

- **Shell**: Oh My Zsh with custom theme
- **Package Manager**: Homebrew (macOS) or apt packages (Linux)
- **CLI Tools**: git, tmux, ripgrep, fzf, etc.
- **Applications**: VS Code, VLC, Obsidian (cross-platform); TextMate (macOS only)
- **Configuration**: Git, Vim, Zsh, Tmux configs

## Platform support

- **macOS**: fully supported (Homebrew + casks, duti defaults, osxkeychain credential helper).
- **Linux**: the installer can provision missing tools on **Debian/Ubuntu** (apt) and **Fedora/RHEL/CentOS** (dnf/yum). With `git`, `curl`, `make`, and `zsh` already installed, no package manager or sudo is needed. It uses Stow if available and creates symlinks directly otherwise. When provisioning packages it also tries to install Stow, falling back to EPEL on RHEL/CentOS if needed.

## Automated/Non-Interactive Installation

For CI/CD, Docker, or other automated environments, pipe straight into bash —
it runs non-interactively with sensible defaults (no flags required):

```bash
curl -fsSL https://raw.githubusercontent.com/hshankar/dotfiles/main/install.sh | bash
```

Git identity is optional. Set it only if you want it configured during install;
otherwise the shared git config is still installed and a reminder is printed
(set it later with `git config --global user.name` / `user.email`).

```bash
export GIT_NAME="Your Name" GIT_EMAIL="your@email.com"
curl -fsSL https://raw.githubusercontent.com/hshankar/dotfiles/main/install.sh | bash
```

> The variables must be `export`ed (or placed before `bash`, not `curl`) so the
> `bash` running the script inherits them — `VAR=val curl ... | bash` sets them
> only for `curl`, which ignores them.

### Environment Variables:

- `GIT_NAME` - (optional) Your full name for Git config
- `GIT_EMAIL` - (optional) Your email for Git config

There are no `NON_INTERACTIVE` or `SUDO` flags. On Linux, missing tools are
installed directly as root, via passwordless sudo, or after a sudo prompt
if stdin is a terminal. A non-interactive user without sudo needs the
required tools installed in advance.

### Multi-user hosts (non-root user after a root install)

The install is per-user: it clones to `~/.dotfiles` and links into `~/`.
If an administrator ran the install as root, the prerequisites (git, curl,
make, zsh, and Stow if available) are installed system-wide, but each non-root
user still needs to run the installer as themselves to get their own shell
config. With the required tools installed, a non-root user can run without
any sudo:

```bash
export GIT_NAME="Your Name" GIT_EMAIL="your@email.com"
curl -fsSL https://raw.githubusercontent.com/hshankar/dotfiles/main/install.sh | bash
```

> The variables must be `export`ed (or placed before `bash`, not `curl`) so
> the `bash` running the script inherits them.

The installer detects the already-present tools and skips the package-manager
step entirely. To set that user's default login shell (which requires sudo or
root), an administrator runs:

```bash
sudo chsh -s "$(command -v zsh)" <username>
```

## Testing

Run the bootstrap and linking regressions on Linux or macOS with
`python3 -B -m unittest discover -s tests -v`. Install Stow to exercise both
linking methods.

Run the full Linux installer in disposable containers with
`python3 -B tests/docker_smoke.py`. It uses official Debian and Fedora
images from Docker Hub and tests root provisioning, preprovisioned users
without sudo, passwordless sudo, and first zsh startup. Pass a case name
such as `debian-no-sudo` to run a single variant. Password-required sudo
and terminal detection are covered by the bootstrap regression tests.
Docker does not run macOS; use the local tests on a real Mac or macOS runner.

## Credits

Credits to webpro at https://github.com/webpro/dotfiles/tree/main for the initial template
webpro's guide: [be the king of your castle!](https://www.webpro.nl/articles/getting-started-with-dotfiles)