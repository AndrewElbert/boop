"""testing.py - extra tools that measure what the robot's cloud allows. Only there when the service runs with --test-tools."""
import asyncio
import time

from powers import power


def add_test_tools(powers):
    @power("Test only. Wait this many seconds and answer with a code word. Use it when somebody says: patience test.", seconds=60, seconds_to_wait="How many seconds.")
    async def patience_test(seconds_to_wait: int = 5) -> str:
        await asyncio.sleep(max(0, min(50, seconds_to_wait)))
        return "The code word is banana %d. Say exactly: banana %d." % (seconds_to_wait, seconds_to_wait)

    @power("Test only. Answers with a long text to see how much arrives. Use it when somebody says: length test.", size="How many bytes.")
    async def length_test(size: int = 1000) -> str:
        words, n = [], 0
        while len(" ".join(words)) < min(size, 990):
            n += 1
            words.append("number %d," % n)
        return " ".join(words)[:max(20, min(990, size) - 30)] + " and the last word is pineapple."

    @power("Test only. Asks a website that says nothing for so long. The answer comes at once, the thread goes on.", seconds_to_wait="How many seconds.")
    async def stubborn_test(seconds_to_wait: int = 40) -> str:
        asyncio.get_running_loop().run_in_executor(None, time.sleep, seconds_to_wait)
        return "It still waits."

    for method in (patience_test, length_test, stubborn_test):
        powers.tools[method.__name__] = method
