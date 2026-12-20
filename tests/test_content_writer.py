"""Test draft parsing without calling an LLM."""

import pytest

from dracarys.skills.content_writer import ContentWriter


@pytest.mark.parametrize(
    "response, expected",
    [
        (
            "INSTAGRAM: Sunrise\nX: Morning\nLINKEDIN: A new day\nTIKTOK: Watch this",
            {"instagram": "Sunrise", "x": "Morning", "linkedin": "A new day", "tiktok": "Watch this"},
        ),
        ("LinkedIn: News\nTikTok: Clip", {"linkedin": "News", "tiktok": "Clip"}),
        ("Instagram: Sunset\nTwitter: Evening", {"instagram": "Sunset", "x": "Evening"}),
        (
            "\n  instagram:  First line\nSecond line  \n\nX:\n  Short version  \n",
            {"instagram": "First line\nSecond line", "x": "Short version"},
        ),
        ("X: Follow us on Instagram: @example", {"x": "Follow us on Instagram: @example"}),
        ("  No platform headers here.\n", {"raw": "  No platform headers here.\n"}),
        ("", {"raw": ""}),
    ],
)
def test_parse_multi_platform(response, expected):
    writer = ContentWriter(engine=None)
    assert writer._parse_multi_platform(response) == expected
