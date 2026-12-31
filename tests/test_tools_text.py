"""Every text of the tools exists in the three languages, with the same places for numbers."""
import re

import pytest

from src import learning
from src.tools_text import MONTHS, TOOLS_TEXT


def shape(value):
    if isinstance(value, dict):
        return {k: shape(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [shape(v) for v in value]
    return sorted(re.findall(r"{(\w+)", value))


@pytest.mark.parametrize("language", TOOLS_TEXT)
def test_same_texts(language):
    assert shape(TOOLS_TEXT[language]) == shape(TOOLS_TEXT["english"]) and len(MONTHS[language]) == 12
    assert set(TOOLS_TEXT[language]["topics"]) == set(learning.TOPICS)
