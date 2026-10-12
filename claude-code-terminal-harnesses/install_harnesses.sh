#!/bin/bash
set -euo pipefail
# Santanu Majumdar - Cross-Agent Terminal Harness Installer
# Supports: Claude Code (~/.claude/skills), Cursor (~/.cursor/rules), Windsurf, and Agent Skills (~/.agents/skills)

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "======================================================"
echo "Installing Tier 3: Santanu Terminal Harnesses..."
echo "======================================================"

install_skill_dirs() {
    local target_dir="$1"
    mkdir -p "$target_dir"
    for file in "$SCRIPT_DIR"/Santanu-*.md; do
        [ -e "$file" ] || continue
        local base
        base="$(basename "$file" .md)"
        local slug
        slug="$(echo "$base" | tr '[:upper:]' '[:lower:]')"
        mkdir -p "$target_dir/$slug"
        {
            echo "---"
            echo "name: $slug"
            echo "description: Big Tech terminal harness ($base) for TPM & Engineering execution."
            echo "---"
            echo ""
            cat "$file"
        } > "$target_dir/$slug/SKILL.md"
    done
}

# 1. Claude Code CLI (SKILL.md open format)
if [ -d "$HOME/.claude" ] || [ "${INSTALL_ALL:-0}" = "1" ]; then
    install_skill_dirs "$HOME/.claude/skills"
    echo "Installed SKILL.md harnesses for Claude Code CLI (~/.claude/skills)"
fi

# 2. Universal Agent Skills (~/.agents/skills)
if [ -d "$HOME/.agents" ] || [ "${INSTALL_ALL:-0}" = "1" ]; then
    install_skill_dirs "$HOME/.agents/skills"
    echo "Installed SKILL.md harnesses for Universal Agents (~/.agents/skills)"
fi

# 3. Cursor IDE
if [ -d "$HOME/.cursor" ] || [ "${INSTALL_ALL:-0}" = "1" ]; then
    mkdir -p "$HOME/.cursor/rules"
    for file in "$SCRIPT_DIR"/Santanu-*.md; do
        [ -e "$file" ] || continue
        local_name="$(basename "$file" .md)"
        cp "$file" "$HOME/.cursor/rules/${local_name}.mdc"
    done
    echo "Installed rules for Cursor IDE (~/.cursor/rules)"
fi

# 4. Windsurf IDE
if [ -d "$HOME/.windsurf" ] || [ "${INSTALL_ALL:-0}" = "1" ]; then
    mkdir -p "$HOME/.windsurf/rules"
    cp "$SCRIPT_DIR"/Santanu-*.md "$HOME/.windsurf/rules/"
    echo "Installed rules for Windsurf IDE (~/.windsurf/rules)"
fi

echo "======================================================"
echo "Done! All Tier 3 harnesses installed cleanly (excluding README.md)."
