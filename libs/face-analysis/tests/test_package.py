import os
import subprocess
import sys
from importlib.metadata import version
from pathlib import Path

import face_analysis

WEB_MODULES = ("fastapi", "starlette", "uvicorn")


def test_version_comes_from_package_metadata() -> None:
    assert face_analysis.__version__ == version("face-analysis")


def test_import_loads_no_web_framework() -> None:
    # A fresh interpreter: in this one, other tests may already have imported FastAPI.
    # The workspace environment has FastAPI installed, so an import would succeed and show here.
    code = (
        "import sys, face_analysis\n"
        f"loaded = sorted(m for m in {WEB_MODULES!r} if m in sys.modules)\n"
        "print(','.join(loaded))\n"
    )
    result = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, check=True, timeout=60
    )

    assert result.stdout.strip() == ""


def test_onnx_runtime_sends_no_telemetry(tmp_path: Path) -> None:
    # With telemetry on, ONNX Runtime stores a device identifier in the home directory when it is
    # loaded. It also stays off when it sees a CI system, which would hide a missing switch, so the
    # fresh interpreter gets an environment with nothing but the home directory.
    subprocess.run(
        [sys.executable, "-c", "import face_analysis.sface"],
        env={"HOME": str(tmp_path)},
        check=True,
        timeout=60,
    )

    assert os.environ["ORT_DISABLE_TELEMETRY"] == "1"
    assert list(tmp_path.iterdir()) == []
