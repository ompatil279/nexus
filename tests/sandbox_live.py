"""Only run on a dedicated, disposable Docker test host."""

import asyncio
import os

from nexus.sandbox import LIMIT, command, run


async def verify():
    os.environ["NEXUS_FIXTURE_CANARY"] = "private"
    normal = await run("""
import os, socket, unittest
class Check(unittest.TestCase):
    def test_sum(self):
        self.assertEqual(sum([3, 5]),8)
        self.assertEqual(os.getuid(),65534)
        self.assertNotIn("NEXUS_FIXTURE_CANARY",os.environ)
        self.assertEqual([n for _,n in socket.if_nameindex()],["lo"])
        with self.assertRaises(OSError):
            open("/tmp/write-test","w")
unittest.main()
""")
    assert normal.state == "passed" and "Ran 1 test" in normal.output, normal
    failed = await run("assert 1 == 2")
    assert failed.state == "failed", failed
    timeout = await run("import time;time.sleep(30)")
    assert timeout.state == "timeout", timeout
    noisy = await run("print('A'*50000)")
    assert (
        noisy.state == "output_limit" and noisy.truncated and len(noisy.output) == LIMIT
    ), noisy.state
    status, rows, _ = await command(
        "ps", "-aq", "--filter", "label=nexus.sandbox=python"
    )
    assert not status and not rows.strip()
    print(
        "Docker normal, failure, offline, read-only, timeout, truncation and cleanup passed"
    )


asyncio.run(verify())
