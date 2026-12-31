"""Tests for py-lint-pydantic plugin."""

from __future__ import annotations

from pathlib import Path

from py_lint.config import Config
from py_lint.engine import analyze_files
from py_lint.models import Finding

from py_lint_pydantic import PydanticPlugin


def _run(tmp_path: Path, rel: str, code: str) -> list[Finding]:
    target: Path = tmp_path / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(code, encoding="utf-8")
    findings, err = analyze_files(
        [target],
        Config(run_ruff=False),
        root=tmp_path,
        include_project_rules=False,
        run_ruff_check=False,
        plugins=[PydanticPlugin()],
    )
    assert err is None
    return findings


def _rules(findings: list[Finding]) -> list[str]:
    return [f.rule for f in findings]


def test_pyd001_flags_v1_config_validator_and_parse_obj(tmp_path: Path) -> None:
    code: str = (
        "from pydantic import BaseModel, validator\n"
        "class Item(BaseModel):\n"
        "    name: str\n"
        "    class Config:\n"
        "        orm_mode = True\n"
        "    @validator('name')\n"
        "    def check(cls, v):\n"
        "        return v\n"
        "x = Item.parse_obj({'name': 'a'})\n"
    )
    assert _rules(_run(tmp_path, "schemas/item.py", code)).count("PYD001") == 3


def test_pyd001_allows_v2_model_config_and_field_validator(tmp_path: Path) -> None:
    code: str = (
        "from pydantic import BaseModel, ConfigDict, field_validator\n"
        "class Item(BaseModel):\n"
        "    model_config = ConfigDict(from_attributes=True)\n"
        "    name: str\n"
        "    @field_validator('name')\n"
        "    @classmethod\n"
        "    def check(cls, v: str) -> str:\n"
        "        return v\n"
    )
    assert "PYD001" not in _rules(_run(tmp_path, "schemas/item.py", code))


def test_pyd002_secret_field_as_plain_str(tmp_path: Path) -> None:
    bad: str = "from pydantic import BaseModel\nclass Cfg(BaseModel):\n    anthropic_api_key: str\n"
    assert "PYD002" in _rules(_run(tmp_path, "schemas/cfg.py", bad))
    good: str = (
        "from pydantic import BaseModel, SecretStr\n"
        "class Cfg(BaseModel):\n"
        "    anthropic_api_key: SecretStr\n"
    )
    assert "PYD002" not in _rules(_run(tmp_path, "schemas/cfg.py", good))


def test_pyd003_mutable_default_literal(tmp_path: Path) -> None:
    bad: str = "from pydantic import BaseModel\nclass Bag(BaseModel):\n    items: list[str] = []\n"
    assert "PYD003" in _rules(_run(tmp_path, "schemas/bag.py", bad))
    good: str = (
        "from pydantic import BaseModel, Field\n"
        "class Bag(BaseModel):\n"
        "    items: list[str] = Field(default_factory=list)\n"
    )
    assert "PYD003" not in _rules(_run(tmp_path, "schemas/bag.py", good))


def test_pyd004_pyd005_pyd006(tmp_path: Path) -> None:
    code: str = (
        "from typing import Any\n"
        "from pydantic import BaseModel\n"
        "class Internal(BaseModel):\n"
        "    payload: dict[str, Any]\n"
        "    def __init__(self, **data: Any) -> None:\n"
        "        super().__init__(**data)\n"
    )
    rules: list[str] = _rules(_run(tmp_path, "domain/services/x.py", code))
    assert "PYD004" in rules
    assert "PYD005" in rules
    assert "PYD006" in rules
