"""Disposable loopback studio. No workstation catalog, worker or account mapping."""
from http.server import ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory

import field_server as app
from storage import FieldStorage
from studios import Studio

HOST = "127.0.0.1:8194"


class DevHandler(app.Handler):
    def dispatch(self, post=False):
        if self.headers.get_all("Host") != [HOST]:
            return self.send_error(403)
        if post and (self.headers.get_all("Origin") != ["http://" + HOST]
                     or self.headers.get_all("Content-Type") != ["application/json"]
                     or self.headers.get_all("X-Field") != ["1"]):
            return self.send_error(403)
        shared = self.path.startswith("/shared/")
        if shared:
            self.path = self.path[len("/shared"):]
        sc = Studio("dev", shared, HOST, provider="development")
        return self.serve_studio(sc, post)


def serve(server_class=ThreadingHTTPServer):
    with TemporaryDirectory(prefix="cauldron-dev-") as temp:
        app.STORE = FieldStorage(Path(temp), {})
        app.STORE.local.mkdir(parents=True)
        for row in app.sharing.starters(app.STORE):
            app.FILES[row["file"]] = dict(row, k="seedplates")
        with server_class(("127.0.0.1", 8194), DevHandler) as server:
            print(f"Temporary studio at http://{HOST}/ - fields disappear on exit.", flush=True)
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass


if __name__ == "__main__":
    serve()
