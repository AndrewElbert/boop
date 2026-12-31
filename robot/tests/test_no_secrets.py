"""The check before a commit finds what is private, says where but never what, and stays quiet otherwise. It runs in a throwaway folder with made-up secrets."""
import json, shutil, subprocess, tempfile
from pathlib import Path
from pretend import check, done, has
import no_secrets

root = Path(tempfile.mkdtemp(prefix="robot-test-git-"))
git = lambda *a: subprocess.run(["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "core.hooksPath=/dev/null", *a], check=True, capture_output=True)
def put(name, text):
    (root / name).parent.mkdir(parents=True, exist_ok=True); (root / name).write_text(text)
KEY, PAGE = "wss://made.up/abcdefghijklmnop", "0123456789abcdef0123"
put(".gitignore", "secrets/\ndata/\n"); put("secrets/point.txt", KEY + "\n"); put("robot/data/remote.key", PAGE)
put("robot/data/settings.json", json.dumps({"stops": [{"station": "Somewhere Square"}]}))
git("init", "-q"); put("a.py", "x = 1\n"); git("add", "."); git("commit", "-q", "-m", "one")
check("nothing changed, nothing to say", no_secrets.look(root) == (0, [], []), no_secrets.look(root))
put("a.py", "x = 2\nwrite = 'me@example.com'\n"); put("b.txt", "hello\n")
check("harmless changes are fine", no_secrets.look(root) == (2, [], []), no_secrets.look(root))
put("b.txt", "hello\nurl = " + KEY + "\n"); put("c.md", "# x\n\nPage key: " + PAGE + "\nWe live near Somewhere Square.\n")
put("d.md", "Write to somebody" + "@mail.org, or open http://192.168" + ".7.9:8095\n")          # in two pieces, or the check would find this line
count, bad, notes = no_secrets.look(root)
check("a secret, a key, a mail address and a home address are found", count == 4 and [b.split(":")[0] for b in bad] == ["b.txt line 2", "c.md line 3", "d.md line 1", "d.md line 1"], bad)
check("it never repeats what it found", not has(" ".join(bad + notes), "made.up") and not any(w in " ".join(bad + notes) for w in (KEY, PAGE, "somebody", ".7.9")), bad)
check("an own stop is only a note", notes == ["c.md line 4 names one of your own stops"], notes)
git("add", "."); check("also when the files are already added", len(no_secrets.look(root)[1]) == 4, no_secrets.look(root))
git("commit", "-q", "-m", "two"); check("--all looks at files that are in Git already", no_secrets.look(root)[1] == [] and len(no_secrets.look(root, True)[1]) == 4, no_secrets.look(root, True))
(root / "b.txt").unlink(); check("a deleted file is no problem", no_secrets.look(root)[:2] == (1, []), no_secrets.look(root))
put("STATE.md", "The Mac is 192.168" + ".7.9\n"); check("STATE.md may name an address at home", no_secrets.look(root)[1:] == ([], ["STATE.md line 1: an address in the home network"]), no_secrets.look(root))
noise = b"\0\x07" + b"\x01k3" + b"@q.xy\x02" * 3
(root / "a.gif").write_bytes(noise); check("the squeezed data of a picture is no mail address", no_secrets.look(root)[1] == [], no_secrets.look(root))
(root / "a.gif").write_bytes(noise + b"\0Artist\0Some Body <some.body" + b"@mail.org>\0" + noise); check("but the one of who made it is", [b.split(": ")[1] for b in no_secrets.look(root)[1]] == ["an e-mail address"], no_secrets.look(root))
(root / "a.gif").write_bytes(noise + KEY.encode() + noise); check("and a secret in a picture is one", [b.split(": ")[1] for b in no_secrets.look(root)[1]] == ["something from point.txt"], no_secrets.look(root)); (root / "a.gif").unlink()
second = root.parent / (root.name + "-second"); git("worktree", "add", "-q", str(second)); (second / "e.txt").write_text("url = " + KEY + "\n")
check("a second copy of the project has no secrets, so they are taken from the first", [b.split(":")[0] for b in no_secrets.look(second)[1]] == ["e.txt line 1"], no_secrets.look(second)); shutil.rmtree(second)
shutil.rmtree(root)
done()
