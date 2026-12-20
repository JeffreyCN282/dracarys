"""Exercise the fallback classifier without a model or network connection."""

import pytest

from dracarys.brain.intent import Intent, IntentClassifier


@pytest.mark.parametrize(
    "message, expected",
    [
        ("post this photo", Intent.POST),
        ("post this: how was your weekend?", Intent.POST),
        ("share this", Intent.POST),
        ("publish my update", Intent.POST),
        ("schedule this for tomorrow", Intent.SCHEDULE),
        ("post this later", Intent.SCHEDULE),
        ("how are my posts doing?", Intent.QUESTION),
        ("what's my engagement?", Intent.QUESTION),
        ("change my timezone", Intent.SETTINGS),
        ("handle everything", Intent.AUTO),
        ("  AUTOPILOT  ", Intent.AUTO),
        ("fire at will", Intent.AUTO),
        ("generate an image of a sunrise", Intent.IMAGE_GENERATE),
        ("create a picture of a lake", Intent.IMAGE_GENERATE),
        ("draw a poster for tomorrow", Intent.IMAGE_GENERATE),
        ("hello", Intent.CHAT),
        ("thanks", Intent.CHAT),
        ("", Intent.CHAT),
        ("a" * 30, Intent.CHAT),
        ("a" * 31, Intent.POST),
    ],
)
def test_classify_simple(message, expected):
    assert IntentClassifier(engine=None).classify_simple(message) is expected
