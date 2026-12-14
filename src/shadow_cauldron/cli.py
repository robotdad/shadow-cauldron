"""Console entry point. Keep mutable studio data outside the installation."""
import argparse
from importlib.metadata import version
import os
from pathlib import Path
import subprocess
import sys

COMMANDS = {
    "init": ("init_studio.py", "Create six starter studies in an empty library"),
    "serve": ("field_server.py", "Open the local studio on loopback port 8191"),
    "worker": ("field_worker.py", "Run the local SDXL worker with configured ComfyUI"),
    "dev": ("dev_studio.py", "Run a disposable CPU studio on loopback port 8194"),
}


def main():
    parser = argparse.ArgumentParser(prog="shadow-cauldron", description=__doc__)
    parser.add_argument("--version", action="version", version="%(prog)s " + version("shadow-cauldron"))
    parser.add_argument("--home", type=Path, default=Path.home() / ".shadow-cauldron",
                        help="Library directory (default: ~/.shadow-cauldron)")
    commands = parser.add_subparsers(dest="command", required=True)
    for name, (_, help_text) in COMMANDS.items():
        commands.add_parser(name, help=help_text)
    args = parser.parse_args()
    home = args.home.expanduser().resolve()
    if args.command in ("serve", "worker") and not (home / "field-guide/catalog.js").is_file():
        parser.error(f"No catalog in {home}. For a new library run 'shadow-cauldron init' "
                     "with the same --home. Restore the catalog for an existing library.")
    script = Path(__file__).parent / "scripts" / COMMANDS[args.command][0]
    env = dict(os.environ, SHADOW_LIBRARY_ROOT=str(home))
    command = [sys.executable, "-u", str(script)]
    # Preserve script-local imports without adding generic module names to site-packages.
    if os.name != "nt":
        os.execve(sys.executable, command, env)
    try:
        return subprocess.call(command, env=env)
    except KeyboardInterrupt:
        return 130
