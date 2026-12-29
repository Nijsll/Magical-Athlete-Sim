"""Smoke tests for the package entry point."""

import io
import unittest
from contextlib import redirect_stdout

from magical_athlete import __version__
from magical_athlete.cli import main


class CliTests(unittest.TestCase):
    def test_default_shows_help(self) -> None:
        output = io.StringIO()
        with redirect_stdout(output):
            status = main([])
        self.assertEqual(status, 0)
        self.assertIn("magical-athlete", output.getvalue())

    def test_version(self) -> None:
        output = io.StringIO()
        with redirect_stdout(output), self.assertRaises(SystemExit) as result:
            main(["--version"])
        self.assertEqual(result.exception.code, 0)
        self.assertIn(__version__, output.getvalue())


if __name__ == "__main__":
    unittest.main()
