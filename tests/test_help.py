"""``--help``, the manual page, and that neither falls behind the code."""

import argparse
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from unittest import mock

import test_support  # noqa: F401  (sys.path)

from claude_pets import __version__, cast, cli
from claude_pets import config as config_mod


def subcommands():
    """The public commands: name -> parser."""
    sub = next(a for a in cli.build_parser()._actions if isinstance(a, argparse._SubParsersAction))
    public = {a.dest for a in sub._choices_actions if a.help != argparse.SUPPRESS}
    return {name: parser for name, parser in sub.choices.items() if name in public}


class HelpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(cli.MAN_PAGE, encoding="utf-8") as fh:
            cls.source = fh.read()
        cls.plain = re.sub(r"\\f[BIRP]", "", cls.source).replace("\\-", "-")

    def section(self, name):
        return re.search(r"^\.SH %s\n(.*?)(?=^\.SH |\Z)" % name, self.plain, re.S | re.M).group(1)

    def test_overview_lists_every_command_once(self):
        listed = [name for _title, names in cli.COMMAND_GROUPS for name in names]
        self.assertEqual(sorted(listed), sorted(subcommands()))
        self.assertNotIn("SUPPRESS", cli.build_parser().format_help())

    def test_every_argument_is_explained(self):
        for name, parser in subcommands().items():
            for action in parser._actions:
                self.assertTrue(action.help, "%s: %s has no help text" % (name, action.dest))
            parser.format_help()

    def test_manual_covers_every_command_and_option(self):
        commands = self.section("COMMANDS")
        for name, parser in subcommands().items():
            self.assertRegex(commands, r"(?m)^(\.B[RI]? )?%s\b" % name)
            for action in parser._actions:
                if action.help != argparse.SUPPRESS:
                    for option in action.option_strings:
                        self.assertIn(option, self.plain, name)

    def test_manual_covers_every_setting_with_its_default(self):
        documented = dict(re.findall(r'^\.BR (\w+) " \(default: "? ?(\w[\w.]*)', self.section("SETTINGS"), re.M))
        expected = {key: "empty" if value == "" else str(value).lower() if isinstance(value, bool) else str(value)
                    for key, value in config_mod.DEFAULTS.items()}
        self.assertEqual(documented, expected)

    def test_manual_names_every_character_and_the_version(self):
        words = set(re.findall(r"\w+", self.section("CHARACTERS")))
        self.assertEqual(set(cast.ALL_SPECIES) - words, set())
        self.assertIn('"claude-pets %s"' % __version__, self.plain)

    @unittest.skipUnless(shutil.which("groff"), "groff is not installed")
    def test_manual_formats_without_warnings(self):
        done = subprocess.run(["groff", "-man", "-Tutf8", "-ww", cli.MAN_PAGE], capture_output=True, text=True)
        self.assertEqual((done.returncode, done.stderr), (0, ""))

    def test_help_opens_the_manual_or_falls_back(self):
        with mock.patch.object(cli.shutil, "which", return_value="/usr/bin/man"), \
                mock.patch.object(cli.subprocess, "call", return_value=0) as call:
            self.assertEqual(cli.main(["help"]), 0)
            call.assert_called_once_with(["man", cli.MAN_PAGE])
        with mock.patch.object(cli.shutil, "which", return_value=None), mock.patch("builtins.print"), \
                mock.patch("argparse.ArgumentParser.print_help") as overview:
            self.assertEqual(cli.main(["help"]), 0)
            overview.assert_called_once_with()

    def test_manual_link_is_made_and_kept(self):
        with tempfile.TemporaryDirectory() as tmp:
            link = os.path.join(tmp, "man1", "claude-pets.1")
            self.assertEqual(cli._link(cli.MAN_PAGE, link), "linked")
            self.assertEqual(cli._link(cli.MAN_PAGE, link), "ok")


if __name__ == "__main__":
    unittest.main()
