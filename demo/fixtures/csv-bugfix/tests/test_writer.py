import unittest

from csvlite.writer import encode_field, write_row


class CsvWriterTests(unittest.TestCase):
    def test_plain_field(self):
        self.assertEqual(encode_field("alpha"), "alpha")

    def test_comma_field_is_quoted(self):
        self.assertEqual(encode_field("a,b"), '"a,b"')

    def test_quote_is_doubled_and_field_is_quoted(self):
        self.assertEqual(encode_field('a"b'), '"a""b"')

    def test_newline_field_is_quoted(self):
        self.assertEqual(encode_field("a\nb"), '"a\nb"')

    def test_mixed_row(self):
        self.assertEqual(write_row(["a,b", 'c"d', "e\nf"]), '"a,b","c""d","e\nf"')

    def test_empty_field(self):
        self.assertEqual(encode_field(""), "")

    def test_integer_field(self):
        self.assertEqual(write_row([1, 2]), "1,2")


if __name__ == "__main__":
    unittest.main()
