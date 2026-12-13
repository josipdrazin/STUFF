# -*- coding: utf-8 -*-
import os
import sys
import time
import ctypes
import platform
import tempfile
import wx
from cefpython3 import cefpython as cef

try:
	from Npp import notepad, NOTIFICATION
	HAS_NPP = True
except ImportError:
	notepad = None
	NOTIFICATION = None
	HAS_NPP = False


class _PerBrowserClientHandler(object):
	"""Per-browser handler attached via browser.SetClientHandler() inside OnAfterCreated."""
	def __init__(self, panel):
		self.panel = panel

	def OnSetFocus(self, browser, source):
		return False

	def OnBeforeClose(self, browser):
		CefBrowserPanel._active_panels.discard(self.panel)
		self.panel.browser = None

	def OnPreKeyEvent(self, browser, event, event_handle, is_keyboard_shortcut_out):
		try:
			vk = event.get("windows_key_code", 0)
			modifiers = event.get("modifiers", 0)
			has_ctrl = bool(modifiers & 4)
			has_alt = bool(modifiers & 8)

			if vk == 116:  # F5
				return True
			if vk == 82 and has_ctrl:  # Ctrl+R / Ctrl+Shift+R
				return True
			if vk in (37, 39) and (has_alt or has_ctrl):  # Alt/Ctrl/AltGr + Left/Right
				return True
		except Exception:
			pass
		return False

class _GlobalClientHandler(object):
	"""Global handler registered via cef.SetGlobalClientHandler() (only OnAfterCreated)."""
	def OnAfterCreated(self, browser):
		hwnd = browser.GetWindowHandle()
		panel = CefBrowserPanel._find_panel_by_child_hwnd(hwnd)
		if panel is not None:
			panel.browser = browser
			browser.SetClientHandler(_PerBrowserClientHandler(panel))
			CefBrowserPanel._active_panels.add(panel)
			wx.CallAfter(panel._on_browser_ready)

class CefBrowserPanel(wx.Panel):
	"""Cross-platform wx.Panel hosting an embedded Chromium (cefpython3) browser."""

	_initialized = False
	_shutting_down = False
	_npp_hooked = False
	_active_panels = set()
	_panels_by_hwnd = {}

	def __init__(self, parent, initial_url="about:blank"):
		super(CefBrowserPanel, self).__init__(
			parent,
			style=wx.BORDER_NONE | wx.CLIP_CHILDREN | wx.FULL_REPAINT_ON_RESIZE
		)
		self.browser = None
		self._creating = False
		self._initial_url = initial_url
		self._pending_url = None
		self._pending_html = None
		self._link_callback = None

		self.ensure_initialized()

		self.Bind(wx.EVT_SIZE, self._on_size)
		self.Bind(wx.EVT_SET_FOCUS, self._on_focus)
		self.Bind(wx.EVT_WINDOW_DESTROY, self._on_destroy)

	@classmethod
	def _find_panel_by_child_hwnd(cls, child_hwnd):
		if child_hwnd in cls._panels_by_hwnd:
			return cls._panels_by_hwnd[child_hwnd]
		for p in cls._panels_by_hwnd.values():
			if p._creating and p.browser is None:
				return p
		return None

	@classmethod
	def ensure_initialized(cls):
		if cls._initialized:
			return

		sys.excepthook = cef.ExceptHook

		cef_dir = os.path.dirname(os.path.abspath(cef.__file__))
		is_win = platform.system() == "Windows"
		subprocess_name = "subprocess.exe" if is_win else "subprocess"

		cache_dir = os.path.join(tempfile.gettempdir(), "npp_wx_cef_cache")
		if not os.path.isdir(cache_dir):
			os.makedirs(cache_dir)

		settings = {
			"multi_threaded_message_loop": is_win,
			"external_message_pump": not is_win,
			"browser_subprocess_path": os.path.join(cef_dir, subprocess_name),
			"resources_dir_path": cef_dir,
			"locales_dir_path": os.path.join(cef_dir, "locales"),
			"cache_path": cache_dir,
			"log_severity": cef.LOGSEVERITY_DISABLE,
			"context_menu": {"enabled": True},
		}

		switches = {
			"disable-gpu": "",
			"disable-gpu-compositing": "",
			"no-proxy-server": "",
		}

		ok = cef.Initialize(settings=settings, switches=switches)
		if not ok:
			raise RuntimeError("cef.Initialize() returned False")

		cef.SetGlobalClientHandler(_GlobalClientHandler())
		cls._initialized = True

		if HAS_NPP and not cls._npp_hooked:
			notepad.callback(cls._on_before_shutdown, [NOTIFICATION.BEFORESHUTDOWN])
			notepad.callback(cls._on_shutdown, [NOTIFICATION.SHUTDOWN])
			cls._npp_hooked = True

	@classmethod
	def _on_before_shutdown(cls, args=None):
		"""Close browsers while HWNDs still exist so OnBeforeClose completes."""
		cls._shutting_down = True
		for panel in list(cls._active_panels):
			if panel.browser is not None:
				panel.browser.CloseBrowser(True)

		deadline = time.time() + 0.5
		while (cls._active_panels or any(p._creating for p in cls._panels_by_hwnd.values())) and time.time() < deadline:
			app = wx.GetApp()
			if app:
				app.ProcessPendingEvents()
			time.sleep(0.01)

	@classmethod
	def _on_shutdown(cls, args=None):
		"""Destroy wx frames/app first, clear all browser refs, then safely shut down CEF."""
		cls._shutting_down = True
		if not cls._initialized:
			return

		for panel in list(cls._active_panels):
			if panel.browser is not None:
				panel.browser.CloseBrowser(True)
				panel.browser = None
		cls._active_panels.clear()
		cls._panels_by_hwnd.clear()

		for win in list(wx.GetTopLevelWindows()):
			if win:
				win.Destroy()

		app = wx.GetApp()
		if app:
			app.ProcessPendingEvents()
			app.ExitMainLoop()

		cls._initialized = False
		# Only call cef.Shutdown() if no browser creation is stuck on TID_UI
		if not any(p._creating for p in cls._panels_by_hwnd.values()):
			try:
				cef.Shutdown()
			except Exception:
				pass

	def set_link_callback(self, callback_fn):
		self._link_callback = callback_fn
		if self.browser is not None:
			bindings = cef.JavascriptBindings(bindToFrames=True, bindToPopups=False)
			bindings.SetFunction("pyNavigateLink", self._handle_js_link)
			bindings.SetFunction("pyShowDevTools", self.show_devtools)
			self.browser.SetJavascriptBindings(bindings)

	def show_devtools(self):
		if self.browser is not None:
			cef.PostTask(cef.TID_UI, self.browser.ShowDevTools)

	def _handle_js_link(self, href):
		if self._link_callback:
			wx.CallAfter(self._link_callback, href)

	def create_browser(self):
		"""Schedule browser creation onto CEF's UI thread via cef.PostTask(cef.TID_UI, ...)."""
		if self.browser is not None or self._creating or not self:
			return
		hwnd = self.GetHandle()
		if not hwnd:
			return

		self._creating = True
		self._panels_by_hwnd[hwnd] = self
		w, h = self.GetClientSize()
		url = self._pending_url or self._initial_url
		self._pending_url = None

		def _create_on_cef_ui_thread():
			if CefBrowserPanel._shutting_down or not CefBrowserPanel._initialized:
				self._creating = False
				return
			window_info = cef.WindowInfo()
			window_info.SetAsChild(hwnd, [0, 0, max(1, w), max(1, h)])
			cef.CreateBrowserSync(windowInfo=window_info, url=url)

		cef.PostTask(cef.TID_UI, _create_on_cef_ui_thread)

	def _on_browser_ready(self):
		self._creating = False
		if not self.browser or not self:
			return
		self._on_size(None)

		if self._link_callback:
			self.set_link_callback(self._link_callback)

		if self._pending_html is not None:
			html_str = self._pending_html
			self._pending_html = None
			self.load_html(html_str)

	def _on_size(self, event=None):
		if event is not None:
			event.Skip()
		if not self.browser:
			return
		w, h = self.GetClientSize()
		w, h = max(1, w), max(1, h)
		if platform.system() == "Windows":
			child_hwnd = self.browser.GetWindowHandle()
			if child_hwnd:
				ctypes.windll.user32.MoveWindow(child_hwnd, 0, 0, w, h, True)
			cef.PostTask(cef.TID_UI, lambda b=self.browser, width=w, height=h: b.SetBounds(0, 0, width, height))
		else:
			self.browser.SetBounds(0, 0, w, h)

	def _on_focus(self, event):
		event.Skip()
		if self.browser:
			self.browser.SetFocus(True)

	def _on_destroy(self, event):
		if event.GetEventObject() is self:
			self._panels_by_hwnd.pop(self.GetHandle(), None)
			self._active_panels.discard(self)
			if self.browser is not None:
				self.browser.CloseBrowser(True)
				self.browser = None
		event.Skip()

	def load_url(self, url):
		if isinstance(url, unicode):
			url = url.encode("utf-8")
		if self.browser:
			self.browser.LoadUrl(url)
		else:
			self._pending_url = url
			self._pending_html = None

	def load_html(self, html_content, base_url="http://docs.local"):
		if isinstance(html_content, unicode):
			html_content = html_content.encode("utf-8")
		if self.browser:
			self.browser.GetMainFrame().LoadString(html_content, base_url)
		else:
			self._pending_html = html_content

	def go_back(self):
		if self.browser and self.browser.CanGoBack():
			self.browser.GoBack()

	def go_forward(self):
		if self.browser and self.browser.CanGoForward():
			self.browser.GoForward()
