"""Check archived responses only. No sockets, services or build steps."""
import csv
import json
from pathlib import Path

base = Path(__file__).resolve().parent
ids = ['smoke-setup'] + ['smoke-inference'] * 3 + ['smoke-exit']


def check(frames):
    assert [v['request_id'] for v in frames] == ids
    assert len({v['work_id'] for v in frames}) == 1
    assert all(v['error']['code'] == 0 for v in frames)
    data = [v['data'] for v in frames[1:4]]
    assert [x['index'] for x in data] == [0, 1, 2]
    assert [x['finish'] for x in data] == [False, False, True]
    assert [x['delta'] for x in data[1:]] == ['hello', '']
    return data[0]['delta']


# Preserve journal order. IDs are reused after service restarts.
entries = []
requests = []
for line in (base / 'service.log').read_text().splitlines():
    if 'on_data:{' in line:
        requests.append(json.loads(line.split('on_data:', 1)[1]))
    if 'send:{' in line:
        entries.append((line.split()[0], json.loads(line.split('send:', 1)[1])))
assert len(entries) == 17 * 5 and len(requests) == 17 * 3
rows, groups = [], []
for i in range(17):
    block = entries[5*i:5*i+5]
    frames = [v for _, v in block]
    delta = check(frames)
    setup, inference, exit_request = requests[3*i:3*i+3]
    assert [x['action'] for x in (setup, inference, exit_request)] == ['setup', 'inference', 'exit']
    assert inference['data']['delta'] == delta
    assert inference['work_id'] == exit_request['work_id'] == frames[0]['work_id']
    rows.append([block[0][0], block[-1][0], frames[0]['work_id'], delta, 'hello', 2, 'true', 0])
    groups.append(frames)

for name in ['terminal-1204.log', 'terminal-1212.log', 'audit/smoke.log']:
    lines = (base / name).read_text().splitlines()
    frames = [json.loads(s) for s in lines if s.startswith('{"created"')]
    check(frames)
    assert 'PASS: setup, streaming inference, exit' in lines
    if name != 'audit/smoke.log':
        assert frames in groups, name
    else:
        replies = [json.loads(s.split('send:', 1)[1]) for s in
                   (base/'audit/gateway.log').read_text().splitlines() if 'send:{' in s]
        assert frames == replies

with (base / 'sessions.csv').open('w', newline='') as f:
    writer = csv.writer(f, lineterminator='\n')
    writer.writerow(['setup_reply_time', 'exit_reply_time', 'work_id', 'delta_0', 'delta_1',
                     'last_index', 'last_finish', 'error_code'])
    writer.writerows(rows)
print('Verified 17 journal sessions and 3 matching client transcripts (2 overlap, 1 isolated).')
