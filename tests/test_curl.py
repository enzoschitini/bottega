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


@pytest.mark.parametrize("flags, method", [
    ("-sX DELETE", "DELETE"), ("-sXPUT", "PUT"), ("-sSLk -X PATCH", "PATCH"), ("-I", "HEAD"), ("--head", "HEAD"),
    ("-sI", "HEAD"), ("-X options", "OPTIONS"),
])
def test_combined_short_flags(flags, method):
    r = from_curl(f"curl {flags} http://x/a")
    assert (r["method"], r["url"], r["body"]) == (method, "http://x/a", "")


def test_json_option():
    r = from_curl("""curl http://x --json '{"a":' --json '1}'""")
    assert r == {"method": "POST", "url": "http://x", "body": '{"a":1}',
                 "headers": "Content-Type: application/json\nAccept: application/json"}
    assert from_curl("curl http://x -H 'accept: text/plain' --json 1")["headers"] == \
        "accept: text/plain\nContent-Type: application/json"


@pytest.mark.parametrize("value, body", [
    ("a b&c", "a+b%26c"), ("=a=b", "a%3Db"), ("name=João x", "name=Jo%C3%A3o+x"),
])
def test_data_urlencode(value, body):
    assert from_curl(f"curl http://x --data-urlencode '{value}'")["body"] == body


@pytest.mark.parametrize("text", ["curl -G http://x/s -d q=1 --data-urlencode 'n=a b'",
                                  "curl --get -d q=1 -d n=a+b http://x/s"])
def test_get_moves_data_to_the_query(text):
    assert from_curl(text) == {"method": "GET", "url": "http://x/s?q=1&n=a+b", "headers": "", "body": ""}


def test_get_appends_to_an_existing_query():
    assert from_curl("curl -G 'http://x/s?a=1#top' -d b=2")["url"] == "http://x/s?a=1&b=2#top"


def test_auth_agent_referer_and_cookie_become_headers():
    r = from_curl("curl http://x -u ana:s3 -A agent -e http://from -b 'a=1; b=2'")
    assert r["headers"] == ("Authorization: Basic YW5hOnMz\nUser-Agent: agent\n"
                            "Referer: http://from\nCookie: a=1; b=2")


@pytest.mark.parametrize("text", [
    "curl --unknown value http://x", "curl -Z http://x", "curl -sZ http://x", "curl --request=PUT http://x",
    "curl -F a=@f http://x", "curl -T file http://x", "curl -b jar.txt http://x",
    "curl --data-urlencode name@file http://x", "curl -X PURGE http://x", "curl -X 'GET; rm x' http://x",
    "curl http://x http://y", "curl http://x | jq", "curl -I http://x -d a=1", "curl http://x -H",
])
def test_what_cannot_be_reproduced_is_refused(text):
    with pytest.raises(ValueError):
        from_curl(text)


@pytest.mark.parametrize("body", ['a ^" b ^& c', "a \\\nb ^\nc `\nd", ' ^"http://y'])
@pytest.mark.parametrize("quote", ["'", '"'])
def test_quoted_data_is_never_rewritten(body, quote):
    if quote == '"':
        body = body.replace('"', "").replace("`", "'").replace("\\\n", "\n")
    r = from_curl(f"curl \\\n  http://x ^\n  --data-raw {quote}{body}{quote}")
    assert r["body"] == body


def test_cmd_quoting_is_found_on_the_url():
    r = from_curl('curl --location ^"http://x/a^" ^\r\n  -d ^"a^\n\nb^"')
    assert (r["url"], r["body"]) == ("http://x/a", "a\nb")


@pytest.mark.parametrize("method", ["GET; calc", "$(calc)", "", "PURGE"])
def test_to_curl_refuses_unknown_methods(method):
    with pytest.raises(ValueError):
        to_curl({"method": method, "url": "http://x", "headers": "", "body": ""}, "")


def test_to_curl_head():
    request = {"method": "HEAD", "url": "http://x", "headers": "", "body": ""}
    assert to_curl(request, "") == "curl -I 'http://x'"
    assert from_curl(to_curl(request, "")) == request
