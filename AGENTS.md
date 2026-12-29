# Boop: start here

For coding agents. A desk robot (M5Stack StackChan), its brain on a Mac, and its own screens. Everything is in `robot/`: read [robot/AGENTS.md](robot/AGENTS.md) first, then only what your task needs.

1. **Ask the owner first** before you use sudo, delete something you did not make, write to the robot's memory, spend money, send something to other people, or push.
2. **Private stays private.** Never print, commit or paste anything from `secrets/`, `.env`, `backups/` or `robot/data/`. No real names, homes, e-mail addresses, train stops or network names in a file that Git takes.
3. The scripts expect this project in `~/homelab`. Git does not take `secrets/`, `backups/`, `logs/`, `tools/` (downloaded kits, 10 GB) and `robot/data/`.
4. macOS brings bash 3.2 and an old `python3`. Use `robot/.venv/bin/python` (3.12), made by `robot/robot setup`.
