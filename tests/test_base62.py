import unittest

from src.base62 import decode, encode


class Base62Tests(unittest.TestCase):
    def test_encode_boundaries(self):
        self.assertEqual(encode(0), "0")
        self.assertEqual(encode(61), "Z")
        self.assertEqual(encode(62), "10")

    def test_decode_boundaries(self):
        self.assertEqual(decode("0"), 0)
        self.assertEqual(decode("Z"), 61)
        self.assertEqual(decode("10"), 62)

    def test_round_trip_large_integer(self):
        number = (1 << 4096) + (62**80) + 123456789
        self.assertEqual(decode(encode(number)), number)

    def test_encode_rejects_invalid_input(self):
        with self.assertRaises(ValueError):
            encode(-1)
        for value in (1.5, "62", True):
            with self.subTest(value=value):
                with self.assertRaises(TypeError):
                    encode(value)

    def test_decode_rejects_invalid_input(self):
        with self.assertRaises(ValueError):
            decode("")
        for value in ("a-b", "é"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    decode(value)
        with self.assertRaises(TypeError):
            decode(None)


if __name__ == "__main__":
    unittest.main()
