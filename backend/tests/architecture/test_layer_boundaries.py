from __future__ import annotations

import ast
from pathlib import Path


APP_ROOT = Path(__file__).resolve().parents[2] / "app"


def _imports(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    modules: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            modules.add(node.module)
    return modules


def test_agent_tools_do_not_bypass_services() -> None:
    violations: list[str] = []
    for path in sorted((APP_ROOT / "agent" / "tools").glob("*.py")):
        for module in _imports(path):
            if module == "app.core.database" or ".repository" in module or ".repositories" in module:
                violations.append(f"{path.relative_to(APP_ROOT)} -> {module}")
    assert violations == []


def test_api_modules_do_not_import_repositories() -> None:
    violations: list[str] = []
    api_files = [APP_ROOT / "api" / "routes.py", *sorted((APP_ROOT / "modules").rglob("api.py"))]
    for path in api_files:
        for module in _imports(path):
            if ".repository" in module or ".repositories" in module:
                violations.append(f"{path.relative_to(APP_ROOT)} -> {module}")
    assert violations == []


def test_main_is_only_the_asgi_entrypoint() -> None:
    main_source = (APP_ROOT / "main.py").read_text(encoding="utf-8")
    assert main_source.strip() == "from app.core.application import create_application\n\napp = create_application()"
