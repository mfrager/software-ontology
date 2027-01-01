import re
import unittest

from se_design.ids import (
    ULID_RE,
    IdError,
    encode_ulid,
    is_ulid,
    new_ulid,
    normalize_ulid,
    validate_ulid,
)

VALID_ULID = "01mb4pay0000014d2pf28aqkff"


class UlidTests(unittest.TestCase):
    def test_valid_lowercase_ulid(self):
        self.assertTrue(is_ulid(VALID_ULID))
        self.assertEqual(validate_ulid(VALID_ULID), VALID_ULID)
        self.assertEqual(normalize_ulid(VALID_ULID), VALID_ULID)
        self.assertIsNotNone(ULID_RE.fullmatch(VALID_ULID))

    def test_new_ulid_is_valid_and_lowercase(self):
        for _ in range(50):
            value = new_ulid()
            self.assertEqual(len(value), 26)
            self.assertEqual(value, value.lower())
            self.assertRegex(value, re.compile(r"^[0-7][0-9a-hjkmnp-tv-z]{25}$"))
            self.assertTrue(is_ulid(value))

    def test_new_ulids_are_unique(self):
        values = {new_ulid() for _ in range(500)}
        self.assertEqual(len(values), 500)

    def test_encode_known_values(self):
        self.assertEqual(encode_ulid(0, bytes(10)), "0" * 26)
        self.assertEqual(encode_ulid(1, bytes(10)), "00000000010000000000000000")
        self.assertEqual(
            encode_ulid(0, bytes.fromhex("ffffffffffffffffffff")),
            "0" * 10 + "z" * 16,
        )

    def test_invalid_ids_are_rejected(self):
        bad = [
            VALID_ULID.upper(),
            VALID_ULID[:-1],
            VALID_ULID + "0",
            "01mb4pay0000014d2pf28aqkfi",  # i
            "01mb4pay0000014d2pf28aqkfl",  # l
            "01mb4pay0000014d2pf28aqkfo",  # o
            "01mb4pay0000014d2pf28aqkfu",  # u
            "81mb4pay0000014d2pf28aqkff",  # timestamp overflow
            "z1mb4pay0000014d2pf28aqkff",  # timestamp overflow
            "FR-01",
            " billing ",
            "",
            123,
            None,
        ]
        for value in bad:
            with self.subTest(value=value):
                self.assertFalse(is_ulid(value))
                with self.assertRaises(IdError) as ctx:
                    validate_ulid(value, where="project.requirements[0].id")
                message = str(ctx.exception)
                self.assertIn("project.requirements[0].id:", message)
                self.assertIn("lowercase ULID", message)
                self.assertIn(repr(value), message)

    def test_normalize_does_not_repair_uppercase(self):
        with self.assertRaises(IdError):
            normalize_ulid(VALID_ULID.upper())

    def test_encode_rejects_bad_inputs(self):
        with self.assertRaises(IdError):
            encode_ulid(-1, bytes(10))
        with self.assertRaises(IdError):
            encode_ulid(1 << 48, bytes(10))
        with self.assertRaises(IdError):
            encode_ulid(0, bytes(9))
        with self.assertRaises(IdError):
            encode_ulid("0", bytes(10))  # type: ignore[arg-type]


if __name__ == "__main__":
    unittest.main()
