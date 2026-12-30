#!/bin/bash

set -e
shopt -s dotglob nullglob

repo=$(cd -- "$(dirname -- "$0")/.." && pwd -P)
config_home=${XDG_CONFIG_HOME:-"$HOME/.config"}

backup() {
    local path=$1 base candidate index=0
    base="$path.bak.$(date +%s)"
    candidate=$base
    while [[ -e "$candidate" || -L "$candidate" ]]; do
        index=$((index + 1))
        printf -v candidate '%s.%06d' "$base" "$index"
    done
    printf 'Backing up %s to %s\n' "$path" "$candidate"
    mv -- "$path" "$candidate"
}

restore() {
    local path=$1 candidate newest= suffix
    for candidate in "$path".bak.*; do
        suffix=${candidate#"$path.bak."}
        if [[ "$suffix" =~ ^[0-9]+(\.[0-9]+)?$ ]]; then
            newest=$candidate
        fi
    done
    if [[ -n "$newest" ]]; then
        if [[ "${2:-}" == prune ]]; then
            rmdir -- "$path" 2>/dev/null || return 0
        fi
        [[ ! -e "$path" && ! -L "$path" ]] || return 0
        printf 'Restoring %s from %s\n' "$path" "$newest"
        mv -- "$newest" "$path"
    fi
}

link_relative() {
    local source=$1 target=$2 parent up=
    parent=$(cd -P -- "${target%/*}" && pwd -P)
    while [[ "$parent" != / && "$source" != "$parent/"* ]]; do
        up="../$up"
        parent=${parent%/*}
        parent=${parent:-/}
    done
    ln -s -- "$up${source#"${parent%/}/"}" "$target"
}

walk() {
    local operation=$1 source=$2 target=$3 entry

    if [[ -L "$target" && "$target" -ef "$source" ]]; then
        if [[ "$operation" == unlink ]]; then
            rm -- "$target"
            restore "$target"
            return 0
        elif [[ -d "$source" && ! -L "$source" ]] ||
            [[ "$operation" == stow && "$(readlink "$target")" == /* ]]; then
            # Unfold legacy directory links; older Stow also rejects absolute links.
            rm -- "$target"
        else
            return 0
        fi
    fi

    if [[ -d "$source" && ! -L "$source" ]]; then
        if [[ "$operation" == unlink ]]; then
            [[ -d "$target" && ! -L "$target" ]] || return 0
        else
            if [[ -L "$target" || ( -e "$target" && ! -d "$target" ) ]]; then
                backup "$target"
            fi
            mkdir -p -- "$target"
        fi
        for entry in "$source"/*; do
            walk "$operation" "$entry" "$target/${entry##*/}"
        done
        if [[ "$operation" == unlink ]]; then
            # Only prune empty directories that covered a backed-up path.
            restore "$target" prune
        fi
    elif [[ "$operation" == unlink ]]; then
        restore "$target"
    else
        if [[ -d "$target" && ! -L "$target" ]]; then
            printf 'Cannot link %s: destination is a directory\n' "$target" >&2
            return 1
        fi
        if [[ -e "$target" || -L "$target" ]]; then
            backup "$target"
        fi
        if [[ "$operation" == manual ]]; then
            link_relative "$source" "$target"
        fi
    fi
}

apply_package() {
    local operation=$1 package=$2 target=$3 entry
    if [[ "$operation" == unlink ]]; then
        [[ -d "$target" ]] || return 0
    else
        mkdir -p -- "$target"
    fi
    for entry in "$repo/$package"/*; do
        walk "$operation" "$entry" "$target/${entry##*/}"
    done
    if [[ "$operation" == stow ]]; then
        stow --no-folding --dir "$repo" --target "$target" "$package"
    fi
}

case "${1:-}" in
    stow|manual|unlink) ;;
    *) printf 'Usage: %s stow|manual|unlink\n' "$0" >&2; exit 2 ;;
esac
if [[ "$1" == stow ]] && ! command -v stow >/dev/null 2>&1; then
    printf 'Stow is required for this target; use make link-no-stow instead.\n' >&2
    exit 1
fi

apply_package "$1" runcom "$HOME"
apply_package "$1" config "$config_home"
apply_package "$1" oh-my-zsh "$HOME/.oh-my-zsh/custom"
apply_package "$1" vim "$HOME/.vim"

if [[ "$1" != unlink ]]; then
    mkdir -p -- "$HOME/.local/runtime"
    chmod 700 "$HOME/.local/runtime"
fi
