"""Oncall Dojo: a practice world for on-call agents, built on Future AGI's Agent Learning Kit.

`oncall_first_response/` is the environment itself, in the kit's environment format. This package
runs agents in it: `episode` plays one scenario on a fresh copy of the sealed world and grades it
with the kit's own check runner, `agents` holds the agents, and `judge` runs them side by side.
"""

__version__ = "0.1.0"
