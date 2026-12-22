"""Property-based tests for display sanitization, arithmetic, and expansion."""

from __future__ import annotations

import random
import unittest

from carapace.display import sanitize_display
from carapace.expand import expand_scalar
from carapace.expand.arithmetic import evaluate_arithmetic
from carapace.variables import ShellState


class TestProperties(unittest.TestCase):
    """Randomized property checks across Carapace core invariants."""

    def test_sanitize_display_strips_all_control_and_bidi_chars(self) -> None:
        """Property: for 500 random strings, output never contains raw C0, C1, DEL, or bidi."""
        rng = random.Random(42)
        forbidden = set(range(0x00, 0x20)) | {0x7F} | set(range(0x80, 0xA0)) | {
            0x202A, 0x202B, 0x202C, 0x202D, 0x202E, 0x2066, 0x2067, 0x2068, 0x2069,
        }
        for _ in range(500):
            chars = [chr(rng.randint(0, 0x2100)) for _ in range(rng.randint(1, 40))]
            cleaned = sanitize_display("".join(chars))
            for ch in cleaned:
                self.assertNotIn(ord(ch), forbidden)

    def test_arithmetic_commutativity_and_distributivity(self) -> None:
        """Property: $((A + B)) == $((B + A)) and $((A * (B + C))) == $((A*B + A*C))."""
        rng = random.Random(99)
        state = ShellState(env={})
        for _ in range(200):
            a = rng.randint(-500, 500)
            b = rng.randint(-500, 500)
            c = rng.randint(-500, 500)
            state.set_var("A", str(a))
            state.set_var("B", str(b))
            state.set_var("C", str(c))
            self.assertEqual(evaluate_arithmetic("A + B", state), evaluate_arithmetic("B + A", state))
            self.assertEqual(
                evaluate_arithmetic("A * (B + C)", state),
                evaluate_arithmetic("A * B + A * C", state),
            )

    def test_single_quoted_scalar_is_always_literal(self) -> None:
        """Property: single-quoted arbitrary ASCII (without ') expands verbatim."""
        rng = random.Random(77)
        state = ShellState(env={"X": "expanded"})
        alphabet = "abc$X\\*?[]{}()0123 \t"
        for _ in range(200):
            inner = "".join(rng.choice(alphabet) for _ in range(rng.randint(0, 25)))
            self.assertEqual(expand_scalar(f"'{inner}'", state), inner)


if __name__ == "__main__":
    unittest.main()
