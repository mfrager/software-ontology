import unittest

from se_design.digest import (
    DigestError,
    canonical_json,
    content_digest,
    content_iri,
    digest_hex,
    is_content_iri,
    normalize_text,
    sha256_hex,
)


class DigestTests(unittest.TestCase):
    def test_canonical_json_sorts_keys_normalizes_lines_and_keeps_array_order(self):
        value = {"b": "x\r\ny", "a": ["z", "a"], "c": {"d": 1, "c": 2}}
        text = canonical_json(value)
        self.assertEqual(text, '{"a":["z","a"],"b":"x\\ny","c":{"c":2,"d":1}}')
        self.assertEqual(canonical_json({"c": {"c": 2, "d": 1}, "a": ["z", "a"], "b": "x\ny"}), text)

    def test_canonical_json_keeps_distinct_array_order(self):
        self.assertNotEqual(canonical_json(["a", "b"]), canonical_json(["b", "a"]))

    def test_equal_content_has_equal_iri_and_changed_field_has_new_iri(self):
        message = {"role": "user", "text": "Hello"}
        same = {"text": "Hello", "role": "user"}
        changed = {"role": "user", "text": "Hello!"}
        first = content_iri("message", message)
        self.assertEqual(first, content_iri("message", same))
        self.assertNotEqual(first, content_iri("message", changed))
        self.assertRegex(first, r"^urn:se-design:llm:message:[0-9a-f]{64}$")
        self.assertTrue(is_content_iri(first))

    def test_digest_format_and_byte_input(self):
        self.assertEqual(digest_hex("abc"), "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad")
        self.assertEqual(sha256_hex(b"abc"), digest_hex("abc"))
        self.assertEqual(content_digest({"a": 1}), "sha256:" + digest_hex({"a": 1}))
        self.assertEqual(normalize_text("a\r\nb\rc"), "a\nb\nc")

    def test_invalid_kind_and_non_serializable_values_fail(self):
        with self.assertRaises(DigestError):
            content_iri("unknown", {"a": 1})
        with self.assertRaises(DigestError):
            canonical_json({"value": object()})
        with self.assertRaises(DigestError):
            canonical_json({"value": float("nan")})
        self.assertFalse(is_content_iri("urn:se-design:llm:message:not-a-digest"))


if __name__ == "__main__":
    unittest.main()
