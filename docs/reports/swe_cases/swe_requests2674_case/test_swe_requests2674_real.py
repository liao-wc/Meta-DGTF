import requests
from requests.adapters import HTTPAdapter
from requests.packages.urllib3.exceptions import ClosedPoolError


class _Pool:
    def urlopen(self, *args, **kwargs):
        raise ClosedPoolError(None, "pool closed")


def test_closed_pool_wrapped_as_connection_error():
    adapter = HTTPAdapter()
    adapter.get_connection = lambda *a, **k: _Pool()
    req = requests.Request("GET", "http://example.com").prepare()
    try:
        adapter.send(req)
    except requests.exceptions.ConnectionError:
        return
    except ClosedPoolError:
        raise AssertionError("raw ClosedPoolError leaked")
    raise AssertionError("no exception raised")
