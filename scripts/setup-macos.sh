#!/bin/zsh
# Installs host dependencies and a local Python environment. Does not contact phones.
set -eu
cd "$(dirname "$0")/.."
[[ "$(uname -s)" == Darwin ]] || { echo 'macOS is required'; exit 1; }
command -v brew >/dev/null || { echo 'Install Homebrew from https://brew.sh first'; exit 1; }
python3 -c 'import sys; assert sys.version_info >= (3, 11), "Python 3.11+ is required"'
export HOMEBREW_NO_AUTO_UPDATE=1
export HOMEBREW_NO_INSTALL_CLEANUP=1
brew list --cask android-platform-tools >/dev/null 2>&1 || brew install --cask android-platform-tools
for package in libimobiledevice ideviceinstaller; do
    brew list --formula "$package" >/dev/null 2>&1 || brew install "$package"
done
python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip setuptools wheel
if [[ "$(uname -m)" == arm64 ]] && .venv/bin/python -c 'import sys; sys.exit(sys.version_info[:2] != (3, 14))'; then
    .venv/bin/python -m pip install -r requirements-macos-arm64-py314.lock
    .venv/bin/python -m pip install --no-build-isolation --no-deps .
else
    .venv/bin/python -m pip install '.[research,dev]'
fi
.venv/bin/python -m pip check
.venv/bin/wamigrate doctor --offline --no-report
