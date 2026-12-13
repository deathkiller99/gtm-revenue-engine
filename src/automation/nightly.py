"""Run the nightly push directly from the command line (the same code n8n triggers through the engine service).

Run:  python -m src.automation.nightly
Useful for a quick check, or when n8n is not running.
"""
from __future__ import annotations

from src.automation import ops, service


def main() -> None:
    service.load_env()
    with ops.connect() as con:
        print(service.push_all(con)["summary"])


if __name__ == "__main__":
    main()
