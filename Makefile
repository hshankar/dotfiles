SHELL = /bin/sh
.DEFAULT_GOAL := all
# Installation targets share the home directory and must run in order.
.NOTPARALLEL:
DOTFILES_DIR := $(CURDIR)
OS := $(shell bin/is-macos >/dev/null 2>&1 && echo macos || echo linux)
HOMEBREW_PREFIX := $(shell bin/is-macos >/dev/null 2>&1 && (bin/is-arm64 >/dev/null 2>&1 && echo /opt/homebrew || echo /usr/local) || echo /home/linuxbrew/.linuxbrew)
# export N_PREFIX = $(HOME)/.n
PATH := $(HOMEBREW_PREFIX)/bin:$(DOTFILES_DIR)/bin:$(PATH)
# SHELLS := /private/etc/shells
BIN := $(HOMEBREW_PREFIX)/bin
export XDG_CONFIG_HOME ?= $(HOME)/.config
export STOW_DIR = $(DOTFILES_DIR)
export ACCEPT_EULA=Y

# All targets are recipe-based (none produce a file artifact). Mark them
# .PHONY so make always runs them. This is critical for `oh-my-zsh`, which
# collides with the repo's own oh-my-zsh/ directory (the themes dir) —
# without .PHONY, make sees the directory and declares the target
# "up to date", so the installer never runs.
.PHONY: all macos linux core-macos sudo packages \
        link link-no-stow unlink brew oh-my-zsh brew-packages cask-apps \
        duti check-deps check-shell ensure-bin-executable minimal packages-only \
        config-only linux-no-sudo

# Check if required commands exist
check-deps: ensure-bin-executable
	@echo "Checking dependencies..."
	@command -v stow >/dev/null 2>&1 || { echo "Error: stow is required but not installed"; exit 1; }
	@if [ "$(OS)" = "macos" ]; then \
		command -v brew >/dev/null 2>&1 || { echo "Error: Homebrew is required but not installed"; exit 1; }; \
	fi
	@echo "All dependencies satisfied"

check-shell:
	@for tool in git curl zsh; do \
		command -v "$$tool" >/dev/null 2>&1 || { \
			echo "Error: $$tool is required. Install it first or run bash install.sh." >&2; exit 1; \
		}; \
	done

# Ensure all bin scripts are executable
ensure-bin-executable:
	@echo "Ensuring bin scripts are executable..."
	@chmod +x bin/* || { echo "Failed to make bin scripts executable"; exit 1; }
	@echo "Bin scripts are now executable"

all: $(OS)

# Selective installation targets
minimal: check-deps oh-my-zsh link
packages-only: brew-packages cask-apps check-deps
config-only: check-deps link
linux-no-sudo: oh-my-zsh link-no-stow

macos: sudo core-macos packages check-deps link duti

linux: oh-my-zsh
	@if command -v stow >/dev/null 2>&1; then \
		$(MAKE) link; \
	else \
		$(MAKE) link-no-stow; \
	fi

core-macos: oh-my-zsh brew

sudo:
	@echo "Requesting sudo access (required for some operations)..."
	sudo -v
	@echo "Sudo access granted"

packages: brew-packages cask-apps

link:
	/bin/bash install/link-home.sh stow

link-no-stow:
	/bin/bash install/link-home.sh manual

unlink:
	/bin/bash install/link-home.sh unlink

brew:
	@if ! is-executable brew; then \
		echo "Installing Homebrew..."; \
		temp_script=$$(mktemp) || { echo "Failed to create temporary file"; exit 1; }; \
		test -n "$$temp_script" || { echo "Empty temporary file path"; exit 1; }; \
		curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh -o "$$temp_script" || { echo "Failed to download Homebrew installer"; exit 1; }; \
		/bin/bash "$$temp_script" || { echo "Homebrew installation failed"; rm -f "$$temp_script"; exit 1; }; \
		rm -f "$$temp_script"; \
		echo "Homebrew installation completed. You may need to add it to your PATH."; \
		if [ "$(OS)" = "macos" ]; then \
			if [ -x "/opt/homebrew/bin/brew" ]; then \
				echo "Homebrew installed at /opt/homebrew (ARM64)"; \
			elif [ -x "/usr/local/bin/brew" ]; then \
				echo "Homebrew installed at /usr/local (Intel)"; \
			else \
				echo "Warning: Homebrew installation completed but brew not found in expected locations"; \
			fi; \
		fi; \
	else \
		echo "Homebrew already installed"; \
	fi

oh-my-zsh: check-shell
	@if [ ! -r "$$HOME/.oh-my-zsh/oh-my-zsh.sh" ]; then \
		if [ -e "$$HOME/.oh-my-zsh" ] || [ -L "$$HOME/.oh-my-zsh" ]; then \
			backup_dir=$$(mktemp -d "$$HOME/.oh-my-zsh.bak.XXXXXXXX") || exit 1; \
			echo "Backing up incomplete ~/.oh-my-zsh to $$backup_dir"; \
			mv "$$HOME/.oh-my-zsh" "$$backup_dir/" || exit 1; \
		fi; \
		echo "Installing Oh My Zsh..."; \
		temp_script=$$(mktemp) || { echo "Failed to create temporary file"; exit 1; }; \
		trap 'rm -f "$$temp_script"' 0; \
		curl -fsSL https://raw.githubusercontent.com/ohmyzsh/ohmyzsh/master/tools/install.sh -o "$$temp_script" || { echo "Failed to download Oh My Zsh installer"; exit 1; }; \
		CHSH=no KEEP_ZSHRC=yes RUNZSH=no /bin/bash "$$temp_script" || { echo "Oh My Zsh installation failed"; exit 1; }; \
		test -r "$$HOME/.oh-my-zsh/oh-my-zsh.sh" || { echo "Oh My Zsh setup did not produce oh-my-zsh.sh"; exit 1; }; \
	else \
		echo "Oh My Zsh already installed"; \
	fi

brew-packages: brew
	@echo "Installing Homebrew packages..."
	@brew bundle --file=$(DOTFILES_DIR)/install/Brewfile || { echo "Some brew packages failed to install, continuing..."; }

cask-apps: brew
	@echo "Installing Homebrew cask applications..."
	@brew bundle --file=$(DOTFILES_DIR)/install/Caskfile || { echo "Some cask apps failed to install, continuing..."; }

duti:
	@duti -v $(DOTFILES_DIR)/install/duti || { echo "Warning: duti failed (some default apps may not be set); continuing"; }