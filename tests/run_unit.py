"""Run every discovered unit test. Treat a skip or empty discovery as a failure."""
import unittest


if __name__ == "__main__":
    suite = unittest.defaultTestLoader.discover("tests/unit")
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    if not result.wasSuccessful() or not result.testsRun or result.skipped:
        raise SystemExit("Unit suite incomplete or failed")
