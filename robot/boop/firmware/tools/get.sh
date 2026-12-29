#!/bin/bash
# get.sh - fetches everything that is needed to build Boop's program, into ~/homelab/tools/robot. No sudo, no Homebrew, nothing outside this folder.
#   stackchan        M5Stack's software for this robot, exactly the version that our hooks fit, with the parts that it needs
#   esp-idf          Espressif's building kit for the chip, in the version that M5Stack uses
#   espressif        its compiler, cmake and ninja
#   boop-simulator   the simulated chip, as a Docker image. Only simulate.sh needs it. Without Docker this step is left out
# What is already there stays as it is. Undo: delete ~/homelab/tools/robot, and: docker image rm boop-simulator
set -eu
main() {
here="$(cd "$(dirname "$0")" && pwd)"; tools="$HOME/homelab/tools/robot"
commit=0ba4c6ba3aa3d910c2240466132fadfcd0b8a7f5                                 # version 1.6.2, December 23, 2026
export IDF_TOOLS_PATH="$tools/espressif" PATH="/usr/local/opt/python@3.12/libexec/bin:$PATH" IDF_GITHUB_ASSETS="dl.espressif.com/github_assets"
mkdir -p "$tools"; cd "$tools"
echo '*' > .gitignore

if [ ! -d stackchan ]; then
    git init -q stackchan
    git -C stackchan remote add origin https://github.com/m5stack/StackChan.git
    git -C stackchan fetch -q --depth 1 origin "$commit"
    git -C stackchan checkout -q "$commit"
    (cd stackchan/firmware && python3 fetch_repos.py)                           # M5Stack's own script: the voice assistant and a few libraries, each in a fixed version
fi

[ -d esp-idf ] || git clone -q -b v6.1 --depth 1 --recursive --shallow-submodules -j 6 https://github.com/espressif/esp-idf.git
python3 esp-idf/tools/idf_tools.py install --targets=esp32s3 required
python3 esp-idf/tools/idf_tools.py install cmake ninja                          # not qemu-xtensa: that build for Intel Macs is broken
python3 esp-idf/tools/idf_tools.py install-python-env --features=core

if command -v docker > /dev/null && docker info > /dev/null 2>&1; then
    if ! docker image inspect boop-simulator > /dev/null 2>&1; then
        mkdir -p simulator; cp "$here/Dockerfile" simulator/
        curl -fsSL -A "home-robot/1.0" -o simulator/qemu.tar.xz \
            https://dl.espressif.com/github_assets/espressif/qemu/releases/download/esp-develop-9.2.2-20260417/qemu-xtensa-softmmu-esp_develop_9.2.2_20260417-x86_64-linux-gnu.tar.xz
        echo "0eecb2a34a5586c0e59110f77b9343b7b336e82fdb0e1a30e1dc1bab8a547e35  simulator/qemu.tar.xz" | shasum -a 256 -c -
        docker build -q -t boop-simulator simulator
    fi
else
    echo "Docker is not running, so there is no simulated chip. Building works without it"
fi
echo "ALL THERE"
}
main
