"""Run every page of one app inside its Docker image, and fail on any exception.

The images install without dev dependencies and copy only their own app, which
the test suite does not. CI pipes this file into each running container:

    docker exec -i <container> python - app_options < docker/smoke_pages.py

Pages that download live data show an error message when they cannot, which is
not an exception, so a provider being down does not fail the build.
"""

import subprocess
import sys
from pathlib import Path

RUN_PAGE = """
import os, sys
from streamlit.testing.v1 import AppTest
# What `streamlit run` puts on the path: the entry script's folder
sys.path.insert(0, os.path.abspath(sys.argv[2]))
app = AppTest.from_file(os.path.abspath(sys.argv[1]), default_timeout=120).run()
for error in app.exception:
    print(error.message, file=sys.stderr)
sys.exit(1 if app.exception else 0)
"""


def main(app_dir: str) -> int:
    """Run the app's entry script and pages; return 1 if any raises."""
    pages = sorted(Path(app_dir).glob("*.py")) + sorted(
        Path(app_dir).glob("pages/*.py")
    )
    if not pages:
        print(f"No pages found in {app_dir}")
        return 1
    failures = 0
    # A process each, as repeated imports in one give false NumPy errors
    for page in pages:
        result = subprocess.run(
            [sys.executable, "-c", RUN_PAGE, str(page), app_dir],
            capture_output=True,
            text=True,
            timeout=300,
        )
        if result.returncode:
            failures += 1
            print(f"FAILED {page}\n{result.stderr[-1500:]}")
    print(f"{len(pages) - failures} of {len(pages)} pages ran cleanly")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
