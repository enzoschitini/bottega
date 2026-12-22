import pytest

from bottega.core.curl import from_curl, to_curl


def test_parse_post():
    r = from_curl("curl -X POST 'http://localhost:8000/a' \\\n -H \"Content-Type: application/json\" -d '{\"n\":1}'")
    assert r == {"method": "POST", "url": "http://localhost:8000/a",
                 "headers": "Content-Type: application/json", "body": '{"n":1}'}


def test_data_implies_post():
    assert from_curl("curl http://x -d a=1")["method"] == "POST"


def test_no_data_implies_get():
    assert from_curl("curl http://x")["method"] == "GET"


@pytest.mark.parametrize("option", ["-d", "--data", "--data-raw", "--data-binary"])
def test_data_options(option):
    assert from_curl(f"curl {option} a=1 http://x")["body"] == "a=1"


def test_repeated_data_and_headers():
    r = from_curl("curl http://x -H 'A: 1' --header 'B: 2' -d a=1 -d b=2")
    assert r["headers"] == "A: 1\nB: 2"
    assert r["body"] == "a=1&b=2"


def test_long_options_and_attached_values():
    r = from_curl("curl.exe --url http://x/y --request delete")
    assert (r["url"], r["method"]) == ("http://x/y", "DELETE")
    assert from_curl("curl -XPUT http://x")["method"] == "PUT"


@pytest.mark.parametrize("continuation", ["\\", "^", "`"])
def test_line_breaks(continuation):
    text = f"curl {continuation}\n  -X PATCH {continuation}\r\n  http://x"
    assert from_curl(text) == {"method": "PATCH", "url": "http://x", "headers": "", "body": ""}


def test_windows_cmd_quoting():
    text = 'curl ^"http://x/a?b=1^&c=2^" ^\n  -H ^"Accept: */*^" ^\n  --data-raw ^"^{^\\^"n^\\^":1^}^"'
    assert from_curl(text) == {"method": "POST", "url": "http://x/a?b=1&c=2",
                               "headers": "Accept: */*", "body": '{"n":1}'}


def test_bash_ansi_quoting():
    assert from_curl("curl http://x --data-raw $'a\\nb\\'c'")["body"] == "a\nb'c"


def test_other_options_do_not_become_the_url():
    r = from_curl("curl -s -o out.txt -A agent --compressed -L example.com/path")
    assert r["url"] == "example.com/path"


def test_data_from_a_file_is_not_read():
    assert from_curl("curl http://x -d @secret.txt")["body"] == "@secret.txt"


def test_to_curl_resolves_base():
    request = {"method": "GET", "url": "{{base}}/users", "headers": " A: 1 \n\n", "body": ""}
    assert to_curl(request, "http://127.0.0.1:8000") == "curl -X GET 'http://127.0.0.1:8000/users' \\\n  -H 'A: 1'"


def test_round_trip_keeps_quotes_in_body():
    request = {"method": "PUT", "url": "http://x/a", "headers": "A: it's\nB: \"2\"",
               "body": "{\n  \"name\": \"O'Brien\", \"path\": \"C:\\\\tmp\"\n}"}
    assert from_curl(to_curl(request, "")) == request


@pytest.mark.parametrize("text", ["rm -rf /", "", "curly http://x", "curl", "curl 'http://x", "http://x"])
def test_not_a_curl(text):
    with pytest.raises(ValueError):
        from_curl(text)
