"""Extract just the verified linux/amd64 executable from conda-forge."""
from hashlib import sha256
from pathlib import Path
from tarfile import open as archive
from zipfile import ZipFile

with ZipFile("/tmp/minio.conda") as package:
    name = next(p for p in package.namelist() if p.startswith("pkg-"))
    with package.open(name) as stream, archive(fileobj=stream, mode="r|zst") as tar:
        for member in tar:
            if member.name == "bin/minio" and member.isfile():
                payload = tar.extractfile(member).read()
                if sha256(payload).hexdigest() != "2d7f3bf188b9a3ea87fd728d36d744ab7f56420cae37faffe134ce021cb4f0fa":
                    raise ValueError("Unexpected executable")
                target = Path("/tmp/minio")
                target.write_bytes(payload)
                target.chmod(0o755)
                break
        else:
            raise ValueError("Missing executable")
