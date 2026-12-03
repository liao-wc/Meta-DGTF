import pytest

skip = True

@pytest.mark.skipif("skip")
def test_should_skip():
    assert True
