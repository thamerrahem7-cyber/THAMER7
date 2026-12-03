# -*- coding: utf-8 -*-
"""THAMER 7 - smart channel manager for Enigma2."""
from Plugins.Plugin import PluginDescriptor

from . import e2

from .version import VERSION  # noqa: F401
_monitor = [None]


def restart_services():
	from .web import server
	if e2.CFG.web.value:
		server.start(e2.engine, e2.CFG.port.value)
	else:
		server.stop()


def main(session, **kwargs):
	e2.apply_language()
	from .ui.main import T7Dashboard
	if e2.CFG.intro.value and e2.CFG.animations.value:
		try:
			from .ui.splash import T7Splash
			session.openWithCallback(lambda *a: session.open(T7Dashboard), T7Splash)
			return
		except Exception as e:
			print("[THAMER7] intro failed: %s" % e)
	session.open(T7Dashboard)


def sessionstart(reason, session=None, **kwargs):
	if reason != 0 or session is None:
		return
	e2.set_session(session)
	try:
		e2.engine()
	except Exception as e:
		print("[THAMER7] engine start failed: %s" % e)
		return
	try:
		from .monitor import Monitor
		_monitor[0] = Monitor(session)
	except Exception as e:
		print("[THAMER7] monitor failed: %s" % e)
	try:
		restart_services()
	except Exception as e:
		print("[THAMER7] web panel failed: %s" % e)


def menu(menuid, **kwargs):
	if menuid == "mainmenu":
		return [("THAMER 7 Channels", main, "thamer7cm_main", 46)]
	return []


def Plugins(**kwargs):
	desc = "Smart channel manager: repair, smart sort, signal care"
	return [
		PluginDescriptor(name="THAMER 7 Channels", description=desc, where=PluginDescriptor.WHERE_PLUGINMENU,
			icon="plugin.png", fnc=main),
		PluginDescriptor(name="THAMER 7 Channels", description=desc, where=PluginDescriptor.WHERE_EXTENSIONSMENU, fnc=main),
		PluginDescriptor(name="THAMER 7 Channels", description=desc, where=PluginDescriptor.WHERE_MENU, fnc=menu),
		PluginDescriptor(where=PluginDescriptor.WHERE_SESSIONSTART, fnc=sessionstart),
	]
