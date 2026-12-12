#!/usr/bin/env python3
"""Local browser demo backed by the running C++ gateway and mock LLM node."""
import argparse
import json
import socket
import subprocess
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

DEMO_GATE = threading.BoundedSemaphore(1)
HTML = Path(__file__).with_name('web-demo.html')


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, data, content_type='application/json; charset=utf-8'):
        body = data if isinstance(data, bytes) else json.dumps(data).encode()
        self.send_response(status)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == '/':
            self.reply(200, HTML.read_bytes(), 'text/html; charset=utf-8')
        elif self.path == '/api/status':
            states = {}
            for name in ('edge-infra-manager', 'edge-infra-test'):
                result = subprocess.run(['systemctl', '--user', 'is-active', name],
                                        capture_output=True, text=True, timeout=3)
                states[name] = result.stdout.strip()
            self.reply(200, states)
        else:
            self.reply(404, {'error': 'Not found'})

    def do_POST(self):
        if self.path != '/api/run':
            self.reply(404, {'error': 'Not found'})
            return
        # Only same-origin browser requests may initiate this local demonstration.
        if self.headers.get('Sec-Fetch-Site') == 'cross-site':
            self.reply(403, {'error': 'Cross-site request rejected'})
            return
        try:
            length = int(self.headers.get('Content-Length', '0'))
            if not 0 < length <= 16384:
                raise ValueError('Invalid request length')
            data = json.loads(self.rfile.read(length))
            message = data.get('message', '')
            if not isinstance(message, str) or not message.strip() or len(message) > 2000:
                raise ValueError('请输入 1–2000 个字符')
        except (ValueError, TypeError, AttributeError) as exc:
            self.reply(400, {'error': str(exc)})
            return
        if not DEMO_GATE.acquire(blocking=False):
            self.reply(409, {'error': '上一条演示请求尚未结束，请稍后重试'})
            return
        self.send_response(200)
        self.send_header('Content-Type', 'application/x-ndjson; charset=utf-8')
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        started = time.perf_counter()
        request_id = 'web-' + uuid.uuid4().hex[:12]
        sock = None
        responses = None
        work_id = None
        exit_attempted = False

        def emit(event, **values):
            values.update(event=event, elapsed_ms=round((time.perf_counter()-started)*1000, 2))
            self.wfile.write((json.dumps(values, ensure_ascii=False)+'\n').encode())
            self.wfile.flush()

        def send(value):
            sock.sendall((json.dumps(value, ensure_ascii=False)+'\n').encode())

        def receive():
            line = responses.readline(65537)
            if not line or len(line) > 65536:
                raise ConnectionError('网关连接关闭或响应过大')
            return json.loads(line)

        def check(value):
            if value.get('error', {}).get('code') != 0:
                raise RuntimeError(json.dumps(value.get('error'), ensure_ascii=False))

        try:
            sock = socket.create_connection(('127.0.0.1', 10001), timeout=8)
            responses = sock.makefile('r', encoding='utf-8')
            emit('connected', request_id=request_id)
            setup = {'request_id': request_id+'-setup', 'work_id': 'llm', 'action': 'setup',
                     'object': 'llm.setup', 'data': {'model': 'test',
                     'response_format': 'llm.utf-8.stream', 'input': 'llm.utf-8.stream', 'enoutput': True}}
            send(setup)
            value = receive()
            check(value)
            work_id = value['work_id']
            emit('setup', work_id=work_id, sent=setup, response=value)
            inference = {'request_id': request_id+'-inference', 'work_id': work_id,
                         'action': 'inference', 'object': 'llm.utf-8.stream',
                         'data': {'delta': message, 'index': 0, 'finish': True}}
            inference_started = time.perf_counter()
            send(inference)
            emit('inference', sent=inference)
            chunks = []
            first_ms = None
            for _ in range(64):
                value = receive()
                check(value)
                stream_data = value['data']
                latency_ms = round((time.perf_counter()-inference_started)*1000, 2)
                if first_ms is None:
                    first_ms = latency_ms
                chunks.append(stream_data['delta'])
                emit('chunk', response=value, inference_ms=latency_ms)
                if stream_data['finish']:
                    break
            else:
                raise RuntimeError('没有收到流式结束标记')
            inference_ms = round((time.perf_counter()-inference_started)*1000, 2)
            exit_attempted = True
            exit_request = {'request_id': request_id+'-exit', 'work_id': work_id, 'action': 'exit'}
            send(exit_request)
            value = receive()
            check(value)
            emit('exit', sent=exit_request, response=value)
            emit('complete', output=''.join(chunks), first_ms=first_ms,
                 inference_ms=inference_ms, work_id=work_id, chunks=len(chunks))
        except (OSError, ValueError, KeyError, RuntimeError, TypeError) as exc:
            try:
                emit('error', message=str(exc))
            except OSError:
                pass
        finally:
            if work_id and not exit_attempted and sock:
                try:
                    sock.settimeout(2)
                    send({'request_id': request_id+'-cleanup', 'work_id': work_id, 'action': 'exit'})
                    receive()
                except (OSError, ValueError):
                    pass
            if responses:
                responses.close()
            if sock:
                sock.close()
            DEMO_GATE.release()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=18082)
    args = parser.parse_args()
    server = ThreadingHTTPServer(('127.0.0.1', args.port), Handler)
    print(f'Infra live demo: http://127.0.0.1:{args.port}', flush=True)
    server.serve_forever()
