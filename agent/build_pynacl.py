"""Build cosmpy's pinned Python bindings with the CVE-2025-69277 fix."""

import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
from urllib.request import urlopen

# Source releases from the Python Cryptographic Authority on PyPI.
SOURCES = {
    "1.6.0": (
        "06/c6/a3124dee667a423f2c637cfd262a54d67d8ccf3e160f3c50f622a85b7723",
        "cb36deafe6e2bce3b286e5d1f3e1c246e0ccdb8808ddb4550bb2792f2df298f2",
    ),
    "1.6.2": (
        "d9/9a/4019b524b03a13438637b11538c82781a5eda427394380381af8f04f467a",
        "018494d6d696ae03c7e656e5e74cdfd8ea1326962cc401bcf018f1ed8436811c",
    ),
}
VERSION = "1.6.0+libsodium.20251231"


def unpack(tmp, version):
    folder, checksum = SOURCES[version]
    name = f"pynacl-{version}"
    archive = tmp / f"{name}.tar.gz"
    url = f"https://files.pythonhosted.org/packages/{folder}/{archive.name}"
    with urlopen(url, timeout=90) as response:
        data = response.read(8 * 1024 * 1024)
    if hashlib.sha256(data).hexdigest() != checksum:
        raise ValueError(f"Unexpected digest for {name}")
    archive.write_bytes(data)
    with tarfile.open(archive, "r:gz") as tar:
        tar.extractall(tmp, filter="data")
    return tmp / name


def build(tmp, dest):
    if os.environ.get("SODIUM_INSTALL"):
        raise ValueError("This build must use the verified vendored libsodium")
    source = unpack(tmp, "1.6.0")
    fixed = unpack(tmp, "1.6.2")
    # Keep the exact Python API and CFFI definitions required by cosmpy.
    sodium = source / "src/libsodium"
    sodium.rename(tmp / "original")
    (fixed / "src/libsodium").rename(sodium)
    for path in (source / "pyproject.toml", source / "src/nacl/__init__.py"):
        text = path.read_text()
        if text.count('"1.6.0"') != 1:
            raise ValueError(f"Unexpected version field in {path}")
        path.write_text(text.replace('"1.6.0"', f'"{VERSION}"'))
    subprocess.run(
        [sys.executable, "-m", "pip", "wheel", "--no-deps", "--no-build-isolation",
         "--no-cache-dir", "--no-index", "--wheel-dir", str(dest), "."],
        cwd=source, check=True, env={**os.environ, "MAKEFLAGS": "-j2"},
    )
    if len(list(dest.glob(f"pynacl-{VERSION}-*.whl"))) != 1:
        raise ValueError("Expected exactly one backported wheel")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python agent/build_pynacl.py WHEEL_DIR")
    output = Path(sys.argv[1]).resolve()
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as directory:
        build(Path(directory), output)
