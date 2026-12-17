"""Генерує OpenAPI-контракти сервісів у docs/api/ (або перевіряє їхню актуальність з --check).

Використання:
    python scripts/export_openapi.py                 # усі сервіси
    python scripts/export_openapi.py user-service    # один сервіс
    python scripts/export_openapi.py user-service --check
"""

from __future__ import annotations

import argparse
import importlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SERVICES = ["user-service", "ride-service", "dispatch-service", "location-service"]


def render(service: str) -> str:
    service_dir = ROOT / "services" / service
    sys.path.insert(0, str(service_dir))
    try:
        for name in [m for m in sys.modules if m == "app" or m.startswith("app.")]:
            del sys.modules[name]
        module = importlib.import_module("app.main")
        spec = module.create_app().openapi()
    finally:
        sys.path.remove(str(service_dir))
    return json.dumps(spec, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("services", nargs="*", default=SERVICES)
    parser.add_argument("--check", action="store_true", help="лише перевірити, без запису")
    args = parser.parse_args()

    outdated = []
    for service in args.services:
        target = ROOT / "docs" / "api" / f"{service}.openapi.json"
        content = render(service)
        if args.check:
            current = target.read_text(encoding="utf-8") if target.exists() else ""
            if current != content:
                outdated.append(service)
        else:
            target.write_text(content, encoding="utf-8")
            print(f"written {target.relative_to(ROOT)}")
    if outdated:
        print("OpenAPI outdated for: " + ", ".join(outdated), file=sys.stderr)
        print("Run: python scripts/export_openapi.py", file=sys.stderr)
        return 1
    if args.check:
        print("OpenAPI contracts are up to date")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
