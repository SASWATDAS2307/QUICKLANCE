import os
import sys
from pathlib import Path
import uvicorn

ROOT_DIR = Path(__file__).resolve().parent
BACKEND_DIR = ROOT_DIR / "backend"
FRONTEND_DIR = ROOT_DIR / "frontend"
DEFAULT_PORT = int(os.getenv("PORT", "1863"))


def main() -> None:
    """Run Quicklance (backend API + mounted frontend) with auto-reload."""
    if str(ROOT_DIR) not in sys.path:
        sys.path.insert(0, str(ROOT_DIR))

    uvicorn.run(
        "backend.main:app",
        host="127.0.0.1",
        port=DEFAULT_PORT,
        reload=True,
        reload_dirs=[str(BACKEND_DIR), str(FRONTEND_DIR)],
        reload_includes=["*.py", "*.html", "*.css", "*.js"],
    )


if __name__ == "__main__":
    main()
