# -*- coding: utf-8 -*-
"""Twisted wrapper that serves the phone control panel on the local network."""
from twisted.web import resource, server
from twisted.internet import reactor

from .api import Api

_listener = [None]


def _s(v):
	return v.decode("utf-8", "replace") if isinstance(v, bytes) else v


class Root(resource.Resource):
	isLeaf = True

	def __init__(self, api):
		resource.Resource.__init__(self)
		self.api = api

	def _do(self, request, method):
		path = _s(request.path)
		query = dict((_s(k), _s(v[0])) for k, v in (request.args or {}).items() if v)
		pin = _s(request.getHeader("X-T7-Pin") or query.get("pin") or "")
		body = request.content.read() if method == "POST" else b""
		code, ctype, data = self.api.handle(method, path, query, body, pin)
		request.setResponseCode(code)
		request.setHeader("Content-Type", ctype)
		request.setHeader("Cache-Control", "no-store")
		if ctype == "application/zip":
			request.setHeader("Content-Disposition", 'attachment; filename="thamer7_bouquets.zip"')
		return data

	def render_GET(self, request):
		return self._do(request, "GET")

	def render_POST(self, request):
		return self._do(request, "POST")


def start(engine_fn, port):
	stop()
	try:
		_listener[0] = reactor.listenTCP(port, server.Site(Root(Api(engine_fn))))
		print("[THAMER7] web panel on port %d" % port)
		return True
	except Exception as e:
		print("[THAMER7] web panel failed: %s" % e)
		return False


def stop():
	if _listener[0] is not None:
		try:
			_listener[0].stopListening()
		except Exception:
			pass
		_listener[0] = None
