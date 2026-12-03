import requests


def _add_foo(args):
    if not args.get("headers"):
        args["headers"] = {}
    args["headers"].update({"X-Foo": "foo"})
    return args


def _add_bar(args):
    if not args.get("headers"):
        args["headers"] = {}
    args["headers"].update({"X-Bar": "bar"})
    return args


def _assert_callable(hooks):
    for h in hooks["args"]:
        assert callable(h) is True


def test_allow_list_of_hooks():
    hooks = [_add_foo, _add_bar]
    r = requests.models.Request()
    r.register_hook("args", hooks)
    _assert_callable(r.hooks)

    r = requests.models.Request(hooks={"args": hooks})
    _assert_callable(r.hooks)
