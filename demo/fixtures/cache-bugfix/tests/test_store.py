import unittest

from cache.store import Cache


class CacheTests(unittest.TestCase):
    def test_put_and_get(self):
        c = Cache()
        c.put("a", 1)
        self.assertEqual(c.get("a"), 1)

    def test_missing_returns_default(self):
        c = Cache()
        self.assertEqual(c.get("missing"), None)
        self.assertEqual(c.get("missing", 7), 7)

    def test_instances_are_isolated(self):
        a = Cache()
        b = Cache()
        a.put("x", 1)
        self.assertEqual(b.get("x"), None)
        b.put("y", 2)
        self.assertEqual(a.get("y"), None)

    def test_clear_does_not_affect_other_instance(self):
        a = Cache()
        b = Cache()
        a.put("k", 1)
        b.put("k", 2)
        a.clear()
        self.assertEqual(b.get("k"), 2)

    def test_overwrite(self):
        c = Cache()
        c.put("k", 1)
        c.put("k", 2)
        self.assertEqual(c.get("k"), 2)


if __name__ == "__main__":
    unittest.main()
