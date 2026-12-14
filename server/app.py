import json

from flask import Flask, request
from werkzeug.exceptions import HTTPException
from werkzeug.serving import ThreadedWSGIServer

from server.security import verify_identity
from server.tls import tls


class Server(ThreadedWSGIServer):
    """Perform mutual TLS in the worker thread before handing off to Flask."""

    def __init__(self, host, port, identity, remote, app):
        self.remote = remote
        self.context = tls(identity, remote, server=True)
        super().__init__(host, int(port), app)
        self.ssl_context = self.context

    def finish_request(self, request, client_address):
        request.settimeout(15)
        try:
            with self.context.wrap_socket(request, server_side=True) as stream:
                verify_identity(stream, self.remote)
                super().finish_request(stream, client_address)
        except OSError:
            return


def create_app(name):
    app = Flask(name, static_folder=None)
    app.config["MAX_CONTENT_LENGTH"] = 65536

    @app.before_request
    def validate():
        # Flask automatically adds HEAD to GET routes. Never issue or consume on HEAD.
        if request.method not in ("GET", "POST"):
            raise ValueError("Unsupported method")
        if request.headers.get("Transfer-Encoding"):
            raise ValueError("Invalid request framing")
        if request.method == "GET" and request.content_length:
            raise ValueError("GET cannot include a body")
        if request.method == "POST" and request.query_string:
            raise ValueError("Use a JSON body for POST")

    @app.after_request
    def no_cache(response):
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.errorhandler(ValueError)
    @app.errorhandler(RecursionError)
    @app.errorhandler(HTTPException)
    def invalid(error):
        return {"message": str(error)}, 400

    @app.errorhandler(PermissionError)
    def unauthorized(error):
        return {"message": str(error)}, 401

    @app.errorhandler(OSError)
    @app.errorhandler(RuntimeError)
    def unavailable(error):
        app.logger.warning("Upstream error %s", error)
        return {"message": "Peer request failed"}, 503

    return app


def body():
    if request.mimetype != "application/json" or not request.content_length:
        raise ValueError("Expected application/json")
    data = json.loads(request.get_data().decode("utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Expected JSON object")
    return data
