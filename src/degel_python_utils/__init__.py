"""Degel Python Utilities is a collection of my useful Python helper functions.

For now, it is still scattershot, but I expect it to grow and self-organize as I merge
in more projects.

"""

from .sys_utils.env import appEnv
from .sys_utils.log_tools import setup_logger

__all__ = [
    "appEnv",
    "setup_logger",
]
