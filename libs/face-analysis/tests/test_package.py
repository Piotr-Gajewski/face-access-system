import subprocess
import sys
from importlib.metadata import version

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
