#!/bin/bash

# Example: Installing dotfiles in a Docker container or CI environment
set -e -o pipefail

# Optional Git identity
export GIT_NAME="Your Name"
export GIT_EMAIL="your@email.com"

# Root can provision missing tools; a non-root user without sudo needs
# git, curl, make, and zsh already installed.
curl -fsSL https://raw.githubusercontent.com/hshankar/dotfiles/main/install.sh | bash

# Start a zsh login shell to pick up the new configuration
exec zsh -l