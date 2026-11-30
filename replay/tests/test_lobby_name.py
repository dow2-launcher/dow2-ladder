#!/usr/bin/env python3
# 30.11.2026 (launcher 1.6.38, SirItos: "the lobby's name in Replays"): POST /replay/api/upload takes X-Lobby-Name (UTF-8, percent-encoded)
# from a signed-in upload only (the launcher's "put into the pool"); the list and the replay's data carry it as lobby_name, the
# search finds it; a match keeps the first name it got (a later upload of the same match fills it only when there was none).
# usage: python3 replay/tests/test_lobby_name.py   (a temp copy, the .rec reader stubbed; nothing live)
import http.client, json, os, shutil, sys, tempfile, threading, urllib.parse
from http.server import ThreadingHTTPServer
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
T = tempfile.mkdtemp(prefix='replay_lobby_'); shutil.copytree(HERE, T + '/app', ignore=shutil.ignore_patterns("__pycache__", "*.bak*", "tests"))
os.makedirs(T + '/data')
sys.argv = ['app']; sys.path.insert(0, T + '/app')
import app as A
A.analyse = lambda rid: None
A.vhash_of = lambda path: None
ME = '76561198000000001'
OTHER = '76561198000000002'
TOK = {'tok-me-0123456789abc': ME, 'tok-other-0123456789': OTHER}
A.who = lambda tok: {'steam': TOK[tok], 'name': 'P'} if tok in TOK else None
# the .rec's own data: the match key is the first bytes after the header (every test upload says which match it is)
def meta(path):
    key = open(path, 'rb').read()[20:28].decode()
    return {'mkey': key, 'map': '2p_fen_dunloch', 'players': [{'name': 'a', 'team': 0, 'race': 'orks', 'pid': 1}, {'name': 'b', 'team': 1, 'race': 'eldar', 'pid': 2}],
            'ticks': 3000, 'recorded': '30.11.2026 18:00'}
A.rec_meta = meta
srv = ThreadingHTTPServer(('127.0.0.1', 0), A.H); threading.Thread(target=srv.serve_forever, daemon=True).start()
def call(method, path, body=b'', headers=None):
    c = http.client.HTTPConnection('127.0.0.1', srv.server_address[1], timeout=30)
    c.request(method, path, body, headers or {}); r = c.getresponse()
    return json.loads(r.read() or b'{}')
def up(match, salt, name=None, token='tok-me-0123456789abc'):
    data = b'\0' * 12 + b'DOW2_REC' + match.encode() + salt.encode() * 64   # other bytes: another file of the same match
    h = {'Content-Type': 'application/octet-stream', 'X-Filename': 'x.rec'}
    if token: h['X-Token'] = token
    if name is not None: h['X-Lobby-Name'] = urllib.parse.quote(name)
    return call('POST', '/replay/api/upload', data, h)
def names(**q):
    j = call('POST', '/replay/api/list', json.dumps(q).encode(), {'Content-Type': 'application/json'})
    return {x['id']: x.get('lobby_name') for x in j.get('items', [])}
fails = []
def check(name, got, want):
    ok = got == want
    print('  %-74s %s' % (name, 'ok' if ok else 'FAIL: got %r, want %r' % (got, want)))
    if not ok: fails.append(name)

r1 = up('match-01', 'a', 'Вечерний 3v3 · только Elite')
check('a signed-in upload: the name kept as it is (UTF-8)', names().get(r1.get('id')), 'Вечерний 3v3 · только Elite')
check('  ... the replay\'s data has it too', call('GET', '/replay/api/r/%s' % r1.get('id')).get('meta', {}).get('lobby_name'), 'Вечерний 3v3 · только Elite')
check('  ... the search finds it', list(names(q='вечерний')), [r1.get('id')])
r2 = up('match-02', 'b', 'Вечерний', token=None)
check('no sign-in (the site, the game): no name taken', names().get(r2.get('id'), 'missing'), None)
up('match-02', 'c', 'Лобби Кастора')
check('the same match from the launcher later: the name filled in', names().get(r2.get('id')), 'Лобби Кастора')
up('match-01', 'd', 'Другое имя')
check('the same match again with another name: the first one stays', names().get(r1.get('id')), 'Вечерний 3v3 · только Elite')
r3 = up('match-03', 'e', 'A\tB\x01\nC  ' + 'x' * 100)
got = names().get(r3.get('id')) or ''
check('control characters as spaces, spaces squeezed, at most 60 characters', (got[:7], len(got)), ('A B C x', 60))
r5 = up('match-05', 'g', '')
up('match-05', 'h', 'Чужое имя', token='tok-other-0123456789')
check('another player\'s upload of my match (it has no name): no name set', names().get(r5.get('id'), 'missing'), None)
r6 = up('match-06', 'i', 'Ли\u202eбби\u200b 1')
check('invisible format characters (bidi, zero width) dropped', names().get(r6.get('id')), 'Либби 1')
r4 = up('match-04', 'f', '   ')
check('only spaces: no name', names().get(r4.get('id'), 'missing'), None)
print('FAILED: %s' % ', '.join(fails) if fails else 'all ok')
srv.shutdown(); shutil.rmtree(T, ignore_errors=True)
sys.exit(1 if fails else 0)
