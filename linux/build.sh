#!/usr/bin/env bash
# Builds dist/CalloutMaster-linux-x86_64.tar.gz (+ .sha256). Needs python3 + pyinstaller.
set -eu
cd "$(dirname "$0")/.."
rm -rf build/linux dist/CalloutMaster
pyinstaller --noconfirm --onedir --console --name callout-engine \
  --distpath build/linux/dist --workpath build/linux/work --specpath build/linux run_callout.py
mkdir -p dist/CalloutMaster
cp -a build/linux/dist/callout-engine dist/CalloutMaster/engine
# chain watcher (watcher/): a Rust sidecar the app starts next to the engine (needs cargo)
cargo build --release --locked --manifest-path watcher/Cargo.toml
cp watcher/target/release/watcher dist/CalloutMaster/engine/watcher
cp -a extension linux/callout-master linux/install.sh dist/CalloutMaster/
cp shell/icons/app.png dist/CalloutMaster/icon.png
rm -rf dist/CalloutMaster/extension/tests
tar -C dist -czf dist/CalloutMaster-linux-x86_64.tar.gz CalloutMaster
(cd dist && sha256sum CalloutMaster-linux-x86_64.tar.gz > CalloutMaster-linux-x86_64.tar.gz.sha256)
echo "built dist/CalloutMaster-linux-x86_64.tar.gz"
