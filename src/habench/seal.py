"""Central gate of the sealed test partition (protocol §14; confirmatory protocol v1.0 §7.2, DP-12).

Every entry point that could touch the test partition asks this module. Until the user's unseal record exists and
matches the freeze (lead η adds that check), the test partition is closed.
"""

from habench.types import SealedError

SEALED = ("test",)


def is_open(partition: str) -> bool:
    return partition not in SEALED


def require_open(partition: str) -> None:
    if not is_open(partition):
        raise SealedError(f"the {partition} partition is sealed")
