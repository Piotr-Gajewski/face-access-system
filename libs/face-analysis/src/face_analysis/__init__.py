"""Face analysis core: detection, recognition (variants K and S) and liveness (P and W).

The package has no web framework dependency. The HTTP layer in ``biometric_service``
and the experiments import it, so both run the same code.
"""

from importlib.metadata import version

__all__ = ["__version__"]

__version__ = version("face-analysis")
