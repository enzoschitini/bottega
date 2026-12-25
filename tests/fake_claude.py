"""Stands in for ``claude -p`` with stream-json input and output. Calls no model.

The text of a user message chooses what happens: ``edit`` asks permission to edit ``a.txt``,
``slow`` never finishes until interrupted, ``die`` ends the process, anything else is answered.
"""

import json
import sys


def emit(**message):
    sys.stdout.write(json.dumps(message) + "\n")
    sys.stdout.flush()


def say(*blocks):
    emit(type="assistant", message={"role": "assistant", "content": list(blocks)})


def done(subtype="success", is_error=False):
    emit(type="result", subtype=subtype, is_error=is_error)


def main():
    resumed = sys.argv[sys.argv.index("--resume") + 1] if "--resume" in sys.argv else ""
    emit(type="system", subtype="init", session_id=resumed or "fake")
    tool = {"file_path": "a.txt", "old_string": "one\ntwo", "new_string": "one\nTWO"}
    for line in sys.stdin:
        message = json.loads(line)
        kind = message["type"]
        if kind == "control_request":
            request = message["request"]
            body = {
                "initialize": {"models": [{"value": "default", "displayName": "Default", "supportedEffortLevels": ["low", "high"]},
                                          {"value": "opus", "displayName": "Opus", "supportedEffortLevels": ["high", "max"]}]},
                "get_usage": {"rate_limits": {"five_hour": {"utilization": 42, "resets_at": "2030-01-01T10:00:00Z"},
                                              "seven_day": {"utilization": 7, "resets_at": None}}},
                "get_context_usage": {"percentage": 12},
            }.get(request["subtype"], {})
            emit(type="control_response",
                 response={"subtype": "success", "request_id": message["request_id"], "response": body})
            if request["subtype"].startswith(("set_", "apply_")):
                say({"type": "text", "text": "got " + json.dumps(request, sort_keys=True)})
            if request["subtype"] == "interrupt":
                done("error_during_execution", True)
        elif kind == "control_response":
            answer = message["response"]["response"]
            allowed = answer["behavior"] == "allow" and answer["updatedInput"] == tool
            emit(type="user", message={"role": "user", "content": [
                {"type": "tool_result", "tool_use_id": "t1", "is_error": not allowed}]})
            say({"type": "text", "text": "edited" if allowed else "not edited"})
            done()
        elif kind == "user":
            content = message["message"]["content"]
            text = "".join(block["text"] for block in content if block["type"] == "text")
            images = sum(block["type"] == "image" for block in content)
            if "die" in text:
                sys.stderr.write("boom\n")
                sys.exit(3)
            if "slow" in text:
                say({"type": "text", "text": "thinking"})
            elif "edit" in text:
                say({"type": "tool_use", "id": "t1", "name": "Edit", "input": tool})
                emit(type="control_request", request_id="r1",
                     request={"subtype": "can_use_tool", "tool_name": "Edit", "input": tool})
            else:
                say({"type": "text", "text": f"heard: {text} ({images} images)" + (f" resumed {resumed}" if resumed else "")})
                done()


if __name__ == "__main__":
    main()
