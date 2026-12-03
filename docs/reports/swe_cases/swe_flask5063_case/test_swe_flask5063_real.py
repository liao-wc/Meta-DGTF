from flask import Flask
from flask.cli import FlaskGroup


def test_routes_subdomain_host_column():
    app = Flask(__name__, static_folder=None)
    app.add_url_rule("/a", subdomain="a", endpoint="a")
    app.add_url_rule("/b", subdomain="b", endpoint="b")
    cli = FlaskGroup(create_app=lambda: app)
    runner = app.test_cli_runner()
    result = runner.invoke(cli, ["routes"])
    assert result.exit_code == 0
    assert "Host" in result.output
