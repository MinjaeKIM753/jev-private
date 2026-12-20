"""Send each prompt to a local model, to the cloud with tags, or to the cloud as is."""

from .router import Policy, PrivateRouter, Route

__all__ = ["PrivateRouter", "Policy", "Route"]
__version__ = "0.1.1"
