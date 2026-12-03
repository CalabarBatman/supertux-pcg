import pytest

from pcg.supertux import sexpr


def test_parse_nested_and_comments():
    tree = sexpr.parse('(level ; a comment\n (name (_ "Hi; there")) (size 3 4))')
    assert tree == ["level", ["name", ["_", '"Hi; there"']], ["size", "3", "4"]]


def test_lookup_helpers():
    tree = sexpr.parse('(obj (x 64) (color 1 0.5 0) (name "main"))')
    assert sexpr.value(tree, "x", cast=int) == 64
    assert sexpr.value(tree, "name") == "main"
    assert sexpr.value(tree, "missing", "default") == "default"
    assert sexpr.numbers(tree, "color", 3) == [1.0, 0.5, 0.0]


@pytest.mark.parametrize("text", ["(a (b)", "(a))", ")"])
def test_unbalanced_raises(text):
    with pytest.raises(ValueError):
        sexpr.parse(text)


def test_build_and_write_round_trip():
    doc = sexpr.node("snowball", sexpr.prop("x", 64), sexpr.prop("solid", True),
                     sexpr.prop("name", 'say "hi"'), sexpr.translatable("title", "Level"))
    assert sexpr.parse(sexpr.write(doc)) == doc


def test_values_are_formatted_like_supertux():
    assert sexpr.prop("solid", False) == ["solid", "#f"]
    assert sexpr.prop("color", 1.0, 0.5, 1) == ["color", "1.0", "0.5", "1"]
    assert sexpr.prop("file", "/music/a.music") == ["file", '"/music/a.music"']


def test_translatable_name_stays_on_one_line():
    assert sexpr.write(sexpr.translatable("name", "X")) == '(name (_ "X"))'
