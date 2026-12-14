"""V-UI launcher: real app on 5097, mock DDS (loopback 5098), mock Tiny. Verification only."""
import os, sys, json, threading, multiprocessing as mp
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
STATE = dict(posts=0, gets=0, tiny_calls=0, tiny_score=0.9)


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, obj):
        b = json.dumps(obj).encode()
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_POST(self):
        n = int(self.headers.get('Content-Length', 0))
        self.rfile.read(n)
        STATE['posts'] += 1
        self._send(dict(code=0, data=dict(task_uuid='t%d' % STATE['posts'])))

    def do_GET(self):
        STATE['gets'] += 1
        self._send(dict(code=0, data=dict(status='success', result=dict(objects=[dict(bbox=[300, 200, 420, 320], score=0.93, category='bottle')]))))


def dds():
    ThreadingHTTPServer(('127.0.0.1', 5098), H).serve_forever()


class D:
    def __init__(s, score, box):
        s.score = score
        s.box_xyxy = box
        s.canonical_class = 'bottle'


class MockTiny:
    model_name = 'IDEA-Research/grounding-dino-tiny'
    is_cloud = False
    state = 'ready'
    error = None

    def detect(self, frame, queries):
        STATE['tiny_calls'] += 1
        return [D(STATE['tiny_score'], [300., 200., 420., 320.])]


if __name__ == '__main__':
    mp.set_start_method('spawn', force=True)
    threading.Thread(target=dds, daemon=True).start()
    import web.services as S
    S.LocalTiny = MockTiny
    import web.app as A
    app = A.create_app()
    from flask import jsonify, request

    @app.get('/__mods')
    def mods():
        bad = [m for m in sys.modules if 'sam2' in m.lower() or 'foundationpose' in m.lower() or m == 'perception.grounding' or m.startswith('perception.hybrid')]
        return jsonify(bad=bad, torch='torch' in sys.modules, transformers='transformers' in sys.modules, box_tracker='perception.box_tracker' in sys.modules)

    @app.get('/__mock')
    def mock():
        if 'score' in request.args:
            STATE['tiny_score'] = float(request.args['score'])
        return jsonify(STATE)
    from werkzeug.serving import make_server
    srv = make_server('127.0.0.1', 5097, app, threaded=True)
    print('READY', flush=True)
    srv.serve_forever()
