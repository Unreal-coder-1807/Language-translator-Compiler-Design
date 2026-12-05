"""Launch the optional MiniLang Streamlit interface."""

import argparse
from importlib.util import find_spec
from pathlib import Path
import subprocess
import sys


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="minilang-ui", description=__doc__)
    parser.add_argument("--port", type=int, default=8501, help="local port (default: 8501)")
    args = parser.parse_args(argv)
    if not 1 <= args.port <= 65535:
        parser.error("--port must be between 1 and 65535")

    if find_spec("streamlit") is None:
        print(
            'Streamlit is required for minilang-ui. Install it with pip install -e ".[ui]".',
            file=sys.stderr,
        )
        return 1

    app = Path(__file__).with_name("app.py").resolve()
    try:
        return subprocess.call([
            sys.executable, "-m", "streamlit", "run", str(app),
            "--server.address=127.0.0.1", f"--server.port={args.port}",
            "--server.showEmailPrompt=false", "--theme.base=light",
        ])
    except KeyboardInterrupt:
        return 0
