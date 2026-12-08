import unittest

from config.loader import load
from config.parser import parse


class ParserTests(unittest.TestCase):
    def test_section_and_key(self):
        data, errors = parse("[db]\nhost = localhost\n")
        self.assertEqual(data["db"]["host"], "localhost")
        self.assertEqual(errors, [])

    def test_quoted_escapes_are_decoded(self):
        data, errors = parse('[app]\nmessage = "line1\\nline2"\n')
        self.assertEqual(data["app"]["message"], "line1\nline2")
        self.assertEqual(errors, [])

    def test_quoted_hash_is_retained(self):
        data, _ = parse('[app]\ncolor = "a # b"\n')
        self.assertEqual(data["app"]["color"], "a # b")

    def test_unquoted_inline_comment_is_stripped(self):
        data, _ = parse("[app]\ncolor = blue # comment\n")
        self.assertEqual(data["app"]["color"], "blue")

    def test_malformed_line_is_reported_and_parsing_continues(self):
        data, errors = parse("[db]\nhost = localhost\nthis is bad\nport = 5433\n")
        self.assertEqual(data["db"]["port"], "5433")
        self.assertEqual(len(errors), 1)
        self.assertEqual(errors[0]["line"], 3)

    def test_duplicate_key_last_wins(self):
        data, _ = parse("[db]\nhost = a\nhost = b\n")
        self.assertEqual(data["db"]["host"], "b")


class LoaderTests(unittest.TestCase):
    def test_env_nested_override(self):
        merged, errors = load("[db]\nhost = localhost\n", {"APP_DB__HOST": "db.example"})
        self.assertEqual(merged["db"]["host"], "db.example")
        self.assertEqual(errors, [])

    def test_env_bool_conversion(self):
        merged, _ = load("", {"APP_APP__DEBUG": "true"})
        self.assertIs(merged["app"]["debug"], True)

    def test_defaults_are_not_mutated(self):
        first, _ = load("[db]\nhost = one\n")
        second, _ = load("")
        self.assertEqual(first["db"]["host"], "one")
        self.assertEqual(second["db"]["host"], "localhost")

    def test_unknown_env_is_ignored(self):
        merged, _ = load("", {"OTHER": "x"})
        self.assertNotIn("other", merged)


if __name__ == "__main__":
    unittest.main()
