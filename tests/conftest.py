import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def wat(body: str) -> bytes:
    import wasmtime
    return bytes(wasmtime.wat2wasm(body))


@pytest.fixture(scope="session")
def build():
    """The compiled codecs. Run `sh codecs/build.sh` once; without a compiler these tests are skipped."""
    b = ROOT / "build"
    if not (b / "drift.wasm").exists():
        pytest.skip("run sh codecs/build.sh first")
    return b


@pytest.fixture(scope="session")
def sample() -> bytes:
    """Five real blocks of events, kept in the repository so the tests need no network."""
    return (ROOT / "tests" / "five_blocks.bin").read_bytes()
