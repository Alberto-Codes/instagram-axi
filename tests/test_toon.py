"""TOON scalar quoting, escapes and arrays, read back by the test decoder."""

import pytest
from toon_decoder import decode

from instagram_axi.adapters.toon import field, lines, scalar, section, table, values


@pytest.mark.parametrize(
    "value,encoded",
    [
        ("plain text", "plain text"),
        ("", '""'),
        (" lead", '" lead"'),
        ("true", '"true"'),
        ("null", '"null"'),
        ("42", '"42"'),
        ("4:32", '"4:32"'),
        ("-Example001", '"-Example001"'),
        ("a,b", '"a,b"'),
        ('say "hi"\\', r'"say \"hi\"\\"'),
        ("two\nlines\tand\r", r'"two\nlines\tand\r"'),
        ("esc\x1b[0m", '"esc\ufffd[0m"'),  # \u001b is not a TOON escape
        ("del\x7f", '"del\ufffd"'),
        ("nul\x00", '"nul\ufffd"'),
        (True, "true"),
        (False, "false"),
        (7, "7"),
    ],
)
def test_scalars_use_only_toon_escapes(value, encoded):
    assert scalar(value) == encoded


def test_surrogates_are_refused():
    with pytest.raises(ValueError):
        scalar("\ud800")


def test_list_form_arrays(capsys):
    lines("help", ["instagram-axi --help", "a, b"])
    lines("examples", [])
    out = capsys.readouterr().out
    assert out == 'help[2]:\n  - instagram-axi --help\n  - "a, b"\nexamples[0]:\n'
    assert decode(out) == {"help": ["instagram-axi --help", "a, b"], "examples": []}


@pytest.mark.parametrize(
    "text",
    ["plain", "", "4:32", "-x", 'q"uote', "back\\slash", "a,b", "true", "1e5", "é"],
)
def test_every_shape_decodes_to_its_input(capsys, text):
    field("value", text)
    field("count", 3)
    values("inline", [text, "x"])
    lines("list", [text])
    table("rows", ("a", "b"), [(text, "y")])
    table("empty", ("a",), [])
    section("object", [("text", text), ("n", 7)])
    assert decode(capsys.readouterr().out) == {
        "value": text,
        "count": 3,
        "inline": [text, "x"],
        "list": [text],
        "rows": [{"a": text, "b": "y"}],
        "empty": [],
        "object": {"text": text, "n": 7},
    }


@pytest.mark.parametrize(
    "text",
    [
        "help[2]:\n  - one\n",
        "help[1]:\n  - one\n  - two\n",
        "rows[1]{a,b}:\n  1\n",
        "flags[3]: a,b\n",
        'bad: "\\x"\n',
        "no newline: x",
        "nothing\n",
        "a: 1\na: 2\n",
        "obj:\n",
        "obj:\n  a: 1\n  a: 2\n",
        "obj:\n  rows[1]: x\n",
        "obj:\n  a:\n",
    ],
)
def test_decoder_refuses_malformed_output(text):
    with pytest.raises(ValueError):
        decode(text)
