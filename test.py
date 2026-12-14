"""Compatibility test entry point used in the Git practice task."""

import unittest


def main() -> int:
    """Discover and run the project test suite."""
    suite = unittest.defaultTestLoader.discover("tests")
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
