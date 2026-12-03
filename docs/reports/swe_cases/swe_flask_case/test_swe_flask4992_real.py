from pathlib import Path
import tempfile

import flask
import tomllib


def test_config_from_file_toml_text_false():
    toml = Path(tempfile.gettempdir()) / "dgtf_flask_config.toml"
    toml.write_text('FOO = "bar"\n', encoding="utf-8")
    app = flask.Flask(__name__)
    app.config.from_file(str(toml), tomllib.load, text=False)
    assert app.config["FOO"] == "bar"
