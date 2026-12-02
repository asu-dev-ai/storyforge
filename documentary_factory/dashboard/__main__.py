from __future__ import annotations

import argparse
import os

import uvicorn


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the Documentary Factory dashboard")
    parser.add_argument("--host", default=os.environ.get("DF_DASHBOARD_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("DF_DASHBOARD_PORT", "8765")))
    parser.add_argument("--jobs-dir", default=os.environ.get("DF_DASHBOARD_JOBS_DIR"))
    parser.add_argument("--output-dir", default=os.environ.get("DF_DASHBOARD_OUTPUT_DIR"))
    parser.add_argument("--reload", action="store_true", help="Enable auto-reload (dev only)")
    args = parser.parse_args(argv)

    if args.reload:
        # reload requires an import string; env vars are read by create_app defaults.
        if args.jobs_dir:
            os.environ["DF_DASHBOARD_JOBS_DIR"] = args.jobs_dir
        if args.output_dir:
            os.environ["DF_DASHBOARD_OUTPUT_DIR"] = args.output_dir
        uvicorn.run(
            "documentary_factory.dashboard.app:app",
            host=args.host,
            port=args.port,
            reload=True,
        )
    else:
        from .app import create_app

        app = create_app(jobs_dir=args.jobs_dir, output_dir=args.output_dir)
        uvicorn.run(app, host=args.host, port=args.port, reload=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
