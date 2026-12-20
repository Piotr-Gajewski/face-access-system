"""Face analysis core: detection, recognition (variants K and S) and liveness (P and W).

The package has no web framework dependency. The HTTP layer in ``biometric_service``
and the experiments import it, so both run the same code.
"""

import os
from importlib.metadata import version

__all__ = ["__version__"]

__version__ = version("face-analysis")

# The official ONNX Runtime packages send usage data to Microsoft by default, and the switch works
# only before the library is loaded (docs/Privacy.md in its repository). This package is always
# imported before its modules, so nothing that uses it can load ONNX Runtime with telemetry on.
os.environ["ORT_DISABLE_TELEMETRY"] = "1"
