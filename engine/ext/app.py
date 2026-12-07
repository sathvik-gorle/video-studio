"""`studio app` — open the Studio: a local web app to set up videos, pick designs and voices, manage presets,
browse the library and give feedback. Binds 127.0.0.1 only. Code lives in engine/app/.

Also runnable directly: `~/VideoStudio/.venv/bin/python engine/ext/app.py [--port N] [--no-open]`.
"""
import importlib.util, sys
from pathlib import Path

ENGINE = Path(__file__).resolve().parent.parent


def _pkg():
    """Load engine/app as package `studio_app` (avoids clashing with this module's own name, `app`)."""
    if "studio_app" in sys.modules:
        return sys.modules["studio_app"]
    init = ENGINE / "app" / "__init__.py"
    spec = importlib.util.spec_from_file_location("studio_app", init, submodule_search_locations=[str(init.parent)])
    mod = importlib.util.module_from_spec(spec)
    sys.modules["studio_app"] = mod
    spec.loader.exec_module(mod)
    return mod


def handler(args):
    _pkg()
    from studio_app import server
    server.serve(port=args.port, open_browser=not args.no_open)


def register(subparsers):
    p = subparsers.add_parser("app", help="open the Studio app (local web UI on 127.0.0.1)")
    p.add_argument("--port", type=int, default=8765, help="port to try first (default 8765)")
    p.add_argument("--no-open", action="store_true", help="don't open the browser")
    p.set_defaults(func=handler)


if __name__ == "__main__":
    import argparse
    if str(ENGINE) not in sys.path:
        sys.path.insert(0, str(ENGINE))
    ap = argparse.ArgumentParser(prog="studio app")
    sp = ap.add_subparsers(dest="cmd")
    register(sp)
    a = ap.parse_args(["app", *sys.argv[1:]])
    a.func(a)
