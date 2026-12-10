"""외부 이름 조회 없이 로컬 데모만 제공한다."""
from functools import partial
from http.server import HTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from socketserver import TCPServer

class LocalServer(HTTPServer):
    def server_bind(self) -> None:
        """역방향 DNS 조회를 생략한다."""
        TCPServer.server_bind(self)
        self.server_name='127.0.0.1'
        self.server_port=self.server_address[1]

if __name__ == '__main__':
    handler=partial(SimpleHTTPRequestHandler,directory=str(Path(__file__).resolve().parent))
    print('http://127.0.0.1:18502',flush=True)
    LocalServer(('127.0.0.1',18502),handler).serve_forever()
