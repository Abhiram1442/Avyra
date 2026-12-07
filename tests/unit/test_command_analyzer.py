import pytest

from backend.engine.command_analyzer import parse_command


def test_simple_command_is_split():
    parsed = parse_command("npm test")
    assert parsed.executable == "npm"
    assert parsed.args == ("test",)
    assert parsed.compound is False
    assert parsed.parse_error is False


@pytest.mark.parametrize(
    "command",
    [
        "echo hi; rm -rf build",
        "npm test && git push",
        "npm test || echo fail",
        "cat file | grep x",
        "echo hi > out.txt",
        "type < in.txt",
        "echo $(whoami)",
        "echo `whoami`",
        "echo %USERNAME%",
        "echo a^b",
        "echo a\nrm -rf x",
    ],
)
def test_compound_commands_are_flagged(command):
    assert parse_command(command).compound is True


def test_windows_path_is_preserved():
    parsed = parse_command(r"dir C:\Projects\demo")
    assert parsed.args == (r"C:\Projects\demo",)


def test_quoted_argument_is_unwrapped():
    parsed = parse_command('echo "hello world"')
    assert parsed.args == ("hello world",)


def test_unbalanced_quote_is_parse_error():
    parsed = parse_command('echo "unterminated')
    assert parsed.parse_error is True


@pytest.mark.parametrize("command", ["", "   "])
def test_empty_command_is_parse_error(command):
    assert parse_command(command).parse_error is True