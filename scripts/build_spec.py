#!/usr/bin/env python3
"""Enrich a local Redocly JSON bundle and rebuild the Yandex Market skill index."""
import argparse
import json
import re
from collections import defaultdict
from pathlib import Path

REFS = Path(__file__).resolve().parents[1] / "references"
SOURCE = "https://github.com/yandex-market/yandex-market-partner-api"
METHODS = {"get", "post", "put", "patch", "delete", "head", "options", "trace"}


def build(spec, revision):
    if not str(spec.get("openapi", "")).startswith("3.") or not spec.get("paths"):
        raise ValueError("Expected a non-empty OpenAPI 3 bundle")
    if not any(s.get("url") == "https://api.partner.market.yandex.ru" for s in spec.get("servers", [])):
        raise ValueError("Not a Yandex Market Partner API specification")
    if not re.fullmatch(r"[a-f0-9]{40}", revision):
        raise ValueError("Use the full upstream Git commit SHA")

    sections = defaultdict(list)
    for path, item in spec["paths"].items():
        if "$ref" in item or not METHODS.intersection(item):
            raise ValueError(f"Unbundled or empty path: {path}")
        for method, op in item.items():
            if method not in METHODS:
                continue
            # Market lists the functional section first, then placement models.
            tags = op.get("tags")
            if not tags:
                raise ValueError(f"Missing section for {method} {path}")
            tag, models = tags[0], tags[1:]
            op["x-ym-section"] = {"tag": tag, "models": models}
            sections[tag].append((path, method, op))
    spec["x-source"] = {"url": f"{SOURCE}/tree/{revision}/openapi", "revision": revision}
    count = sum(map(len, sections.values()))
    lines = [
        "# Yandex Market Partner API — индекс категорий", "",
        f"Источник: [официальный репозиторий, `{revision[:10]}`]({spec['x-source']['url']}). "
        f"Полный спек: [yandex-market-openapi.json](./yandex-market-openapi.json) "
        f"({len(spec['paths'])} путей / {count} операций).", "",
        "**Не читай OpenAPI целиком.** Используй `scripts/lookup_endpoint.py` (`tags`/`search`/`show`).", "",
        "В квадратных скобках — теги моделей размещения из спецификации. "
        "Если их нет, проверь применимость метода по описанию.", "",
        "Категории отсортированы по числу эндпоинтов.", "",
    ]
    for tag, ops in sorted(sections.items(), key=lambda entry: (-len(entry[1]), entry[0])):
        lines.extend([f"## {tag} ({len(ops)})", ""])
        for path, method, op in sorted(ops):
            models = ",".join(op["x-ym-section"]["models"])
            suffix = f" [{models}]" if models else ""
            if op.get("deprecated"):
                suffix += " ⚠️ deprecated"
            lines.append(f"- `{method.upper():6s} {path}` — {op.get('summary', '')}{suffix}")
        lines.append("")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bundled", type=Path, required=True)
    parser.add_argument("--revision", required=True, help="Upstream commit used for the bundle")
    args = parser.parse_args()
    spec = json.loads(args.bundled.read_text(encoding="utf-8"))
    index = build(spec, args.revision)
    (REFS / "yandex-market-openapi.json").write_text(
        json.dumps(spec, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (REFS / "index.md").write_text(index, encoding="utf-8")


if __name__ == "__main__":
    main()
