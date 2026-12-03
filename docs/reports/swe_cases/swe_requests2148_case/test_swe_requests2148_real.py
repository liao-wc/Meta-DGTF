import socket

import requests


class _Raw:
    def stream(self, *args, **kwargs):
        raise socket.error("connection reset")

    def read(self, *args, **kwargs):
        raise socket.error("connection reset")


def test_socket_error_wrapped_as_connection_error():
    r = requests.Response()
    r.raw = _Raw()
    try:
        list(r.iter_content(chunk_size=16))
    except requests.exceptions.ConnectionError:
        return
    except socket.error:
        raise AssertionError("raw socket.error leaked")
    raise AssertionError("no exception raised")
