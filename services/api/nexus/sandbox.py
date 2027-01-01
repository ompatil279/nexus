"""Docker CLI boundary for a dedicated worker host. No local interpreter fallback."""

import asyncio
import os
import re
from dataclasses import dataclass
from uuid import uuid4

LIMIT = 16384


@dataclass(frozen=True)
class Result:
    state: str
    output: str = ""
    truncated: bool = False
    exit_code: int | None = None


def specification(name: str, image: str) -> list[str]:
    return [
        "create",
        "--pull=never",
        "--name",
        name,
        "--label",
        "nexus.sandbox=python",
        "--network=none",
        "--ipc=none",
        "--read-only",
        "--user=65534:65534",
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges",
        "--pids-limit=16",
        "--cpus=0.5",
        "--memory=128m",
        "--memory-swap=128m",
        "--ulimit",
        "nofile=64:64",
        "--ulimit",
        "core=0:0",
        "--log-driver=none",
        "--interactive",
        "--entrypoint=/usr/bin/timeout",
        image,
        "-s",
        "KILL",
        "4",
        "/usr/local/bin/python",
        "-I",
        "-B",
        "-u",
        "-",
    ]


async def command(
    *args: str, data: bytes = b"", seconds: float = 6
) -> tuple[int, bytes, bool]:
    p = await asyncio.create_subprocess_exec(
        "docker",
        *args,
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.STDOUT,
        env={"PATH": os.environ["PATH"]},
    )
    assert p.stdin and p.stdout
    buf = bytearray()
    try:
        async with asyncio.timeout(seconds):
            p.stdin.write(data)
            p.stdin.close()
            while block := await p.stdout.read(8192):
                if len(buf) + len(block) > LIMIT:
                    return -1, bytes(buf + block)[:LIMIT], True
                buf.extend(block)
            return await p.wait(), bytes(buf), False
    finally:
        if p.returncode is None:
            try:
                p.kill()
            except ProcessLookupError:
                pass
            await p.communicate()


async def run(source: str) -> Result:
    image = os.getenv("NEXUS_PYTHON_IMAGE", "")
    unavailable = Result("unavailable")
    if not re.fullmatch("sha256:[0-9a-f]{64}", image):
        return unavailable
    name = "nexus-job-" + uuid4().hex
    try:
        status, volumes, _ = await command(
            "image",
            "inspect",
            "--format",
            "{{if .Config.Volumes}}1{{else}}0{{end}}",
            image,
        )
        if status or volumes.strip() != b"0":
            return unavailable
        try:
            status, _, _ = await command(*specification(name, image))
            if status:
                return unavailable
            # Verify installed controls before attaching source to the stopped container.
            status, config, _ = await command(
                "inspect",
                "--format",
                "{{.HostConfig.NetworkMode}} {{.HostConfig.ReadonlyRootfs}} {{.HostConfig.Memory}} {{.HostConfig.NanoCpus}} {{.HostConfig.PidsLimit}} {{len .Mounts}}",
                name,
            )
            if status or config.strip() != b"none true 134217728 500000000 16 0":
                return unavailable
            try:
                code, raw, truncated = await command(
                    "start",
                    "--attach",
                    "--interactive",
                    name,
                    data=source.encode(),
                    seconds=9,
                )
            except TimeoutError:
                return Result("timeout")
            if code in (125, 126, 127):
                return unavailable
            state = (
                "output_limit"
                if truncated
                else "passed"
                if code == 0
                else "timeout"
                if code in (124, 137)
                else "failed"
            )
            result = Result(
                state,
                raw.decode(errors="replace").replace("\x00", "�"),
                truncated,
                None if truncated else code,
            )
        finally:
            removed, _, _ = await command("rm", "-f", "-v", name)
        return unavailable if removed else result
    except (OSError, TimeoutError):
        return unavailable
