"""Build and seal oncall_first_response with the Agent Learning Kit.

    python -m oncall_first_response.build --out DIR
"""

from pathlib import Path

from fi.alk.environments.designed import main

if __name__ == "__main__":
    raise SystemExit(main(Path(__file__).parent))
