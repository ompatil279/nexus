import asyncio

from nexus.sandbox import run, specification


def test_unavailable(monkeypatch):
    monkeypatch.delenv("NEXUS_PYTHON_IMAGE", raising=False)
    assert asyncio.run(run("print('test')")).state == "unavailable"
    monkeypatch.setenv("NEXUS_PYTHON_IMAGE", "sha256:" + "0" * 64)
    monkeypatch.setenv("PATH", "/nonexistent")
    assert asyncio.run(run("print('test')")).state == "unavailable"


def test_limits():
    argv = specification("test", "image")
    assert {
        "--network=none",
        "--read-only",
        "--memory=128m",
        "--cpus=0.5",
        "--cap-drop=ALL",
        "--pids-limit=16",
        "--security-opt=no-new-privileges",
        "--user=65534:65534",
        "--pull=never",
    }.issubset(argv)
    assert not any(
        x.startswith(("--env", "--mount", "--volume", "--privileged")) for x in argv
    )
