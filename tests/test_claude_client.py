import pytest

from agents.claude_client import parse_json_array


@pytest.mark.parametrize("text", ['[{"a": 1}]', '```json\n[{"a": 1}]\n```', '```\n[{"a": 1}]\n```'])
def test_parses_array_with_or_without_fences(text):
    assert parse_json_array(text) == [{"a": 1}]


@pytest.mark.parametrize("text", ["", "not json", '{"a": 1}', '"text"', "null", '["a"]', '[{"a": 1}, 2]'])
def test_anything_but_an_array_of_objects_is_none(text):
    assert parse_json_array(text) is None
