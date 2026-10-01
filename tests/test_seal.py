import pytest

from habench.seal import is_open, require_open
from habench.types import SealedError


def test_test_partition_is_closed_and_dev_cal_open():
    assert is_open("dev") and is_open("cal") and not is_open("test")
    require_open("dev")
    with pytest.raises(SealedError):
        require_open("test")
