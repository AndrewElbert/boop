"""What a test writes goes away with it. Import this before the first folder is made: then all of them lie in one, and that is deleted at the end.
Before, the tests had left 14,400 folders and 15 GB on this Mac in two days."""
import atexit, os, shutil, tempfile
tempfile.tempdir = tempfile.mkdtemp(prefix="boop-")         # a short name: the path of a socket in there may have only 104 letters
atexit.register(lambda mine=os.getpid(): os.getpid() == mine and shutil.rmtree(tempfile.tempdir, True))              # a copy of this process (fork) leaves it alone
