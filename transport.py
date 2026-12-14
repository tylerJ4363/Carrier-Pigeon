import json
import socket
from http.client import HTTPSConnection

from server.tls import tls


class Connection(HTTPSConnection):
    def connect(self):
        # Route to the configured IP while verifying the logical certificate name.
        with socket.create_connection(self.destination, timeout=self.timeout) as raw:
            self.sock = self._context.wrap_socket(raw, server_hostname=self.host)


def request(host, port, identity, remote, path, data=None):
    conn = Connection(remote, context=tls(identity, remote), timeout=8)
    conn.destination = (host, int(port))
    try:
        conn.request("GET" if data is None else "POST", path,
                     None if data is None else json.dumps(data),
                     {"Content-Type": "application/json"})
        response = conn.getresponse()
        result = json.load(response)
        if response.status != 200:
            raise RuntimeError(f"{response.status}: {result['message']}")
        return result
    finally:
        conn.close()
