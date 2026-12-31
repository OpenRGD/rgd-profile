"""Explicit loopback only, used by the same browser acceptance test."""
from wsgiref.simple_server import make_server
from rgd_profile.preview import make_app

with make_server("127.0.0.1", 0, lambda environ,start: []) as server:
    origin = f"http://127.0.0.1:{server.server_port}"
    server.set_app(make_app(test_origin=origin))
    print(origin + "/", flush=True)
    server.serve_forever()
