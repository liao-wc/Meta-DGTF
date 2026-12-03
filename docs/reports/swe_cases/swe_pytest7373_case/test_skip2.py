import pytest

skip = False

@pytest.mark.skipif("skip")
def test_should_not_skip():
    assert True
