"""Where the tests find the repository's files, whatever folder a test module lives in."""

from pathlib import Path

API = Path(__file__).resolve().parents[2]  # api/
REPO = API.parent
TESTS = API / "tests"
FIXTURES = TESTS / "fixtures"
