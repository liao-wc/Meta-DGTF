import pytest
def test_this(request):
    request.node.add_marker(pytest.mark.xfail(reason="xfail"))
    assert 0
