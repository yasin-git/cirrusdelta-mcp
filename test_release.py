"""Keep the published examples and client configuration reproducible."""

import json
import subprocess
import sys
from pathlib import Path
from xml.etree import ElementTree

from build_demo import build

ROOT = Path(__file__).resolve().parent


def test_dashboard_matches_fixtures(tmp_path):
    output = tmp_path / "preview.html"
    build(output)
    text = output.read_text(encoding="utf-8")
    assert text == (ROOT / "demo.html").read_text(encoding="utf-8")
    assert text.count("<article ") == 3
    assert "CirrusDelta" in text


def test_readme_configuration():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    config = json.loads(readme.split("```json", 1)[1].split("```", 1)[0])
    args = config["mcpServers"]["cirrusdelta"]["args"]
    assert (ROOT / args[-1]).is_file()
    assert ElementTree.parse(ROOT / "assets/mark.svg").getroot().tag.endswith("}svg")


def test_cli_demo_from_another_directory(tmp_path):
    raw = subprocess.check_output([sys.executable, str(ROOT / "server.py"), "--demo"], cwd=tmp_path)
    assert json.loads(raw) == json.loads((ROOT / "demo.json").read_bytes())
