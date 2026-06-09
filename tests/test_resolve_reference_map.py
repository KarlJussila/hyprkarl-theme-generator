import unittest

from palette_utils import resolve_reference_map


def _hex(v, _resolved):
    return None


HEX_RE_STR = r"^#[0-9a-fA-F]{6}$"
import re
_HEX = re.compile(HEX_RE_STR)


def is_hex(v):
    return bool(_HEX.fullmatch(v))


def deref_dollar(v, resolved):
    if v.startswith("$"):
        return resolved.get(v[1:])
    return None


class ResolveReferenceMapTests(unittest.TestCase):
    def test_terminal_values_resolve_immediately(self):
        result = resolve_reference_map(
            {"a": "#aabbcc", "b": "#112233"},
            is_terminal=is_hex,
            deref=deref_dollar,
        )
        self.assertEqual(result, {"a": "#aabbcc", "b": "#112233"})

    def test_single_ref_chain_resolves(self):
        result = resolve_reference_map(
            {"base": "#ff0000", "alias": "$base"},
            is_terminal=is_hex,
            deref=deref_dollar,
        )
        self.assertEqual(result["alias"], "#ff0000")

    def test_transitive_chain_resolves(self):
        # A → B → C → hex
        result = resolve_reference_map(
            {"root": "#abcdef", "mid": "$root", "leaf": "$mid"},
            is_terminal=is_hex,
            deref=deref_dollar,
        )
        self.assertEqual(result["leaf"], "#abcdef")
        self.assertEqual(result["mid"], "#abcdef")

    def test_circular_ref_exits_without_infinite_loop(self):
        result = resolve_reference_map(
            {"a": "$b", "b": "$a"},
            is_terminal=is_hex,
            deref=deref_dollar,
        )
        # Neither can resolve — both absent from output
        self.assertNotIn("a", result)
        self.assertNotIn("b", result)

    def test_unresolvable_ref_omitted_resolved_retained(self):
        result = resolve_reference_map(
            {"good": "#001122", "bad": "$missing"},
            is_terminal=is_hex,
            deref=deref_dollar,
        )
        self.assertIn("good", result)
        self.assertNotIn("bad", result)

    def test_empty_input_returns_empty(self):
        self.assertEqual(
            resolve_reference_map({}, is_terminal=is_hex, deref=deref_dollar),
            {},
        )

    def test_non_hex_non_ref_value_is_not_terminal_and_not_derefable(self):
        # A value that is neither a hex colour nor a $ref should be omitted.
        result = resolve_reference_map(
            {"plain": "some string", "ok": "#ffffff"},
            is_terminal=is_hex,
            deref=deref_dollar,
        )
        self.assertIn("ok", result)
        self.assertNotIn("plain", result)


if __name__ == "__main__":
    unittest.main()
