#!/usr/bin/env python3
"""Check setup, streamed output, and cleanup against the mock LLM node."""
import argparse
import json
import socket


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=10001)
    args = parser.parse_args()
    with socket.create_connection((args.host, args.port), timeout=10) as sock:
        with sock.makefile("r", encoding="utf-8") as responses:
            def send(value):
                sock.sendall((json.dumps(value, ensure_ascii=False) + "\n").encode())

            def receive(request_id):
                line = responses.readline()
                if not line:
                    raise ConnectionError("Server closed the connection")
                value = json.loads(line)
                assert value["error"]["code"] == 0, value
                assert value["request_id"] == request_id, value
                print(json.dumps(value, ensure_ascii=False), flush=True)
                return value

            send({"request_id": "smoke-setup", "work_id": "llm", "action": "setup",
                  "object": "llm.setup", "data": {"model": "test",
                  "response_format": "llm.utf-8.stream", "input": "llm.utf-8.stream",
                  "enoutput": True}})
            work_id = receive("smoke-setup")["work_id"]
            try:
                message = "infra 链路验证"
                send({"request_id": "smoke-inference", "work_id": work_id,
                      "action": "inference", "object": "llm.utf-8.stream",
                      "data": {"delta": message, "index": 0, "finish": True}})
                chunks = []
                for index in range(10):
                    response = receive("smoke-inference")
                    assert response["work_id"] == work_id, response
                    data = response["data"]
                    assert data["index"] == index, data
                    chunks.append(data["delta"])
                    if data["finish"]:
                        break
                else:
                    raise AssertionError("No stream finish marker")
                assert "".join(chunks) == message + "hello", chunks
            finally:
                send({"request_id": "smoke-exit", "work_id": work_id, "action": "exit"})
                receive("smoke-exit")
            print("PASS: setup, streaming inference, exit")


if __name__ == "__main__":
    main()
