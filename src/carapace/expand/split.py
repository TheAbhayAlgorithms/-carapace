"""Quote-aware POSIX IFS field splitting."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class WordSegment:
    """A piece of an expanded word with quote and expansion provenance."""

    text: str
    quoted: bool
    from_expansion: bool


def split_fields(segments: list[WordSegment], ifs: str | None = " \t\n") -> list[list[WordSegment]]:
    """Split a word's segments into fields on unquoted expansion IFS chars."""
    if ifs == "":
        return [segments] if segments else []
    ifs_chars = " \t\n" if ifs is None else ifs
    ws_ifs = frozenset(ch for ch in ifs_chars if ch in (" ", "\t", "\n"))
    non_ws_ifs = frozenset(ch for ch in ifs_chars if ch not in ws_ifs)

    fields: list[list[WordSegment]] = []
    cur: list[WordSegment] = []
    has_content = False

    for seg in segments:
        if seg.quoted or not seg.from_expansion:
            if seg.text or seg.quoted:
                cur.append(seg)
                has_content = True
            continue

        buf: list[str] = []
        i = 0
        n = len(seg.text)
        while i < n:
            ch = seg.text[i]
            if ch in ws_ifs:
                if buf:
                    cur.append(WordSegment("".join(buf), quoted=False, from_expansion=True))
                    buf = []
                    has_content = True
                if has_content:
                    fields.append(cur)
                    cur = []
                    has_content = False
                while i < n and seg.text[i] in ws_ifs:
                    i += 1
                continue
            if ch in non_ws_ifs:
                if buf:
                    cur.append(WordSegment("".join(buf), quoted=False, from_expansion=True))
                    buf = []
                    has_content = True
                fields.append(cur)
                cur = []
                has_content = False
                i += 1
                continue
            buf.append(ch)
            has_content = True
            i += 1
        if buf:
            cur.append(WordSegment("".join(buf), quoted=False, from_expansion=True))

    if has_content:
        fields.append(cur)
    return fields
