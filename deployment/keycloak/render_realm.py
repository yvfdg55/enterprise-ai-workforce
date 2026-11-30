#!/usr/bin/env python3
"""Render a deployment-specific Keycloak realm without storing secrets in Git."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from urllib.parse import urlsplit

TEMPLATE = Path(__file__).with_name("eaw-realm.template.json")


def validate_origin(value: str) -> str:
    parsed = urlsplit(value.strip())
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or parsed.username is not None
        or parsed.password is not None
        or parsed.path not in {"", "/"}
        or parsed.query
        or parsed.fragment
        or ".example." in parsed.hostname
        or parsed.hostname.endswith(".invalid")
    ):
        raise argparse.ArgumentTypeError(
            "Console origin must be a real HTTPS origin without credentials, path, query, or fragment"
        )
    return f"https://{parsed.netloc}"


def replace_markers(value: object, origin: str) -> object:
    if isinstance(value, str):
        return value.replace("@@CONSOLE_ORIGIN@@", origin)
    if isinstance(value, list):
        return [replace_markers(item, origin) for item in value]
    if isinstance(value, dict):
        return {key: replace_markers(item, origin) for key, item in value.items()}
    return value


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--console-origin", required=True, type=validate_origin)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()

    realm = replace_markers(json.loads(TEMPLATE.read_text(encoding="utf-8")), args.console_origin)
    rendered = json.dumps(realm, ensure_ascii=False, indent=2) + "\n"
    if "@@" in rendered:
        raise SystemExit("Unresolved template marker in rendered Keycloak realm")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(rendered, encoding="utf-8")
    os.chmod(args.output, 0o600)
    print(f"Rendered Keycloak realm for {args.console_origin}: {args.output}")


if __name__ == "__main__":
    main()
