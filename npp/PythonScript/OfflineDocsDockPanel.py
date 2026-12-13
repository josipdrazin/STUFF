# -*- coding: utf-8 -*-
import os
import re
import json
import codecs
import urllib
import threading
import wx
from helpers import to_unicode

try:
	from html.parser import HTMLParser
	from html import unescape as html_unescape
except ImportError:
	from HTMLParser import HTMLParser
	html_unescape = HTMLParser().unescape

from Npp import notepad
from npp_dock import NppDockablePanel
from cef_browser import CefBrowserPanel


def _expand_is_where(css_text):
	"""Properly distribute :is(a, b) and :where(a, b) across comma-separated selectors."""
	def _replace_rule(m):
		sel_group = m.group(1)
		if ":is(" not in sel_group and ":where(" not in sel_group:
			return m.group(0)
		expanded = []
		for sel in sel_group.split(","):
			sub_m = re.search(r":(?:is|where)\(([^()]+)\)", sel)
			if sub_m:
				inner_parts = [p.strip() for p in sub_m.group(1).split(",") if p.strip()]
				prefix = sel[:sub_m.start()]
				suffix = sel[sub_m.end():]
				for part in inner_parts:
					expanded.append(prefix + part + suffix)
			else:
				expanded.append(sel)
		return ", ".join(expanded) + " {"

	for _ in range(4):
		new_text = re.sub(r"([^{};]+?)\{", _replace_rule, css_text)
		if new_text == css_text:
			break
		css_text = new_text
	return css_text


def downgrade_modern_css(css_text):
	"""Downgrade post-2018 CSS syntax so cefpython3 (Chromium 66) renders it cleanly."""
	css_text = re.sub(r"@layer\s+[^{;]+;", "", css_text)
	css_text = re.sub(r"@layer[^{]*\{", "@media all {", css_text)
	css_text = re.sub(r"@container[^{]*\{", "@media all {", css_text)

	css_text = _expand_is_where(css_text)

	for _ in range(3):
		css_text = re.sub(r"light-dark\(\s*([^,()]+?)\s*,\s*([^()]+?)\s*\)", r"\1", css_text)

	css_text = re.sub(r'(\bcontent\s*:\s*"[^"]*")\s*/\s*"[^"]*"', r'\1', css_text)
	css_text = re.sub(r"(\bcontent\s*:\s*'[^']*')\s*/\s*'[^']*'", r'\1', css_text)

	css_text = re.sub(
		r"(\d+(?:\.\d+)?)lh\b",
		lambda m: "{0}em".format(float(m.group(1)) * 1.5),
		css_text
	)

	css_text = re.sub(r"\bmask-image\s*:", "-webkit-mask-image:", css_text)
	css_text = re.sub(r"\bmask-size\s*:", "-webkit-mask-size:", css_text)

	css_text = re.sub(
		r"\brgb\(\s*(\d+%?)\s+(\d+%?)\s+(\d+%?)\s*/\s*([^)]+)\)",
		r"rgba(\1, \2, \3, \4)",
		css_text,
		flags=re.IGNORECASE
	)
	css_text = re.sub(
		r"\brgb\(\s*(\d+%?)\s+(\d+%?)\s+(\d+%?)\s*\)",
		r"rgb(\1, \2, \3)",
		css_text,
		flags=re.IGNORECASE
	)
	css_text = re.sub(
		r"\bhsl\(\s*([\d.]+(?:deg|rad|turn)?)\s+([\d.]+%)\s+([\d.]+%)\s*/\s*([^)]+)\)",
		r"hsla(\1, \2, \3, \4)",
		css_text,
		flags=re.IGNORECASE
	)

	css_text = re.sub(
		r"\binset\s*:\s*([^;}{]+);",
		lambda m: "top:{0};right:{0};bottom:{0};left:{0};".format(m.group(1).strip()),
		css_text
	)
	css_text = re.sub(
		r"\b(margin|padding)-inline\s*:\s*([^;}{]+);",
		lambda m: "{0}-left:{1};{0}-right:{1};".format(m.group(1), m.group(2).strip()),
		css_text
	)
	css_text = re.sub(
		r"\b(margin|padding)-block\s*:\s*([^;}{]+);",
		lambda m: "{0}-top:{1};{0}-bottom:{1};".format(m.group(1), m.group(2).strip()),
		css_text
	)
	return css_text


class _InProcessDocParser(HTMLParser):
	def __init__(self):
		HTMLParser.__init__(self)
		self.in_title = False
		self.in_heading = False
		self.skip_depth = 0
		self.title_parts = []
		self.heading_parts = []
		self.text_parts = []

	def handle_starttag(self, tag, attrs):
		t = tag.lower()
		if t == "title":
			self.in_title = True
		elif t in ("h1", "h2", "h3"):
			self.in_heading = True
		elif t in ("script", "style", "nav", "noscript", "svg"):
			self.skip_depth += 1

	def handle_endtag(self, tag):
		t = tag.lower()
		if t == "title":
			self.in_title = False
		elif t in ("h1", "h2", "h3"):
			self.in_heading = False
		elif t in ("script", "style", "nav", "noscript", "svg") and self.skip_depth > 0:
			self.skip_depth -= 1

	def handle_data(self, data):
		if self.skip_depth > 0:
			return
		clean = u" ".join(data.split())
		if not clean:
			return
		if self.in_title:
			self.title_parts.append(clean)
		elif self.in_heading:
			self.heading_parts.append(clean)
		else:
			self.text_parts.append(clean)


def discover_doc_sources(base_dir):
	base_dir = to_unicode(base_dir)
	sources = {}
	if not os.path.isdir(base_dir):
		return sources

	for name in sorted(os.listdir(base_dir)):
		full = os.path.join(base_dir, name)
		if os.path.isdir(full):
			sources[to_unicode(name)] = full

	if os.path.isfile(os.path.join(base_dir, "compiled_index.json")) or not sources:
		sources[to_unicode(os.path.basename(base_dir))] = base_dir

	return sources


class OfflineDocsDockPanel(NppDockablePanel):
	PANEL_NAME = u"Offline Docs Viewer"
	DOCKING = "right"
	DEFAULT_SIZE = (360, 600)

	def __init__(self):
		super(OfflineDocsDockPanel, self).__init__()
		self.SetBackgroundColour(wx.Colour(245, 245, 245))

		self.base_docs_dir = to_unicode(
			os.path.join(notepad.getPluginConfigDir(), "PythonScript\\docs")
		)
		self.doc_sources = discover_doc_sources(self.base_docs_dir)
		self.pages = []
		self.filtered = []
		self._history = []
		self._history_idx = -1
		self._current_doc_path = None
		self._queued_doc_path = None
		self._css_cache = {}
		self.browser_panel = None

		main_sizer = wx.BoxSizer(wx.VERTICAL)

		# 1. Source selector + Re-index button + Search input
		top_bar = wx.BoxSizer(wx.HORIZONTAL)
		self.source_choice = wx.Choice(self, choices=sorted(self.doc_sources.keys()))
		self.btn_reindex = wx.Button(self, label=u"\u21bb", size=(28, -1))
		self.btn_reindex.SetToolTip(u"Rebuild search index & CSS cache for this folder")
		top_bar.Add(self.source_choice, 1, wx.EXPAND | wx.RIGHT, 4)
		top_bar.Add(self.btn_reindex, 0, wx.EXPAND)

		self.search_ctrl = wx.SearchCtrl(self, style=wx.TE_PROCESS_ENTER)
		self.search_ctrl.SetDescriptiveText(u"Search docs (title, path, or content)...")

		main_sizer.Add(top_bar, 0, wx.EXPAND | wx.ALL, 4)
		main_sizer.Add(self.search_ctrl, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 4)

		# 2. Compact results list
		self.results_list = wx.ListBox(self, size=(-1, 140))
		main_sizer.Add(self.results_list, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 4)

		# 3. Navigation bar (< Back, Forward >, current path)
		nav_bar = wx.BoxSizer(wx.HORIZONTAL)
		self.btn_back = wx.Button(self, label=u"<", size=(28, 24))
		self.btn_fwd = wx.Button(self, label=u">", size=(28, 24))
		self.path_label = wx.StaticText(
			self,
			label=u"",
			style=wx.ST_NO_AUTORESIZE | wx.ST_ELLIPSIZE_MIDDLE
		)
		nav_bar.Add(self.btn_back, 0, wx.RIGHT, 2)
		nav_bar.Add(self.btn_fwd, 0, wx.RIGHT, 6)
		nav_bar.Add(self.path_label, 1, wx.ALIGN_CENTER_VERTICAL)
		main_sizer.Add(nav_bar, 0, wx.EXPAND | wx.LEFT | wx.RIGHT | wx.BOTTOM, 4)

		# 4. Placeholder container for deferred Chromium initialization
		self.browser_host = wx.Panel(self)
		self.browser_host_sizer = wx.BoxSizer(wx.VERTICAL)
		self.browser_host.SetSizer(self.browser_host_sizer)
		main_sizer.Add(self.browser_host, 1, wx.EXPAND)

		self.SetSizer(main_sizer)

		# Bind events
		self.Bind(wx.EVT_SIZE, self._on_panel_resize)
		self.source_choice.Bind(wx.EVT_CHOICE, self._on_source_changed)
		self.btn_reindex.Bind(wx.EVT_BUTTON, self._on_reindex_clicked)
		self.search_ctrl.Bind(wx.EVT_TEXT, self._on_search)
		self.results_list.Bind(wx.EVT_LISTBOX, self._on_select_page)
		self.btn_back.Bind(wx.EVT_BUTTON, self._on_nav_back)
		self.btn_fwd.Bind(wx.EVT_BUTTON, self._on_nav_forward)

		if self.source_choice.GetCount() > 0:
			self.source_choice.SetSelection(0)
			self._load_selected_source()

	def _get_active_source_dir(self):
		idx = self.source_choice.GetSelection()
		if idx == wx.NOT_FOUND:
			return self.base_docs_dir
		return self.doc_sources.get(self.source_choice.GetString(idx), self.base_docs_dir)

	def _on_panel_resize(self, event):
		self.Layout()
		if self.browser_panel is not None:
			self.browser_panel._on_size(None)
		event.Skip()

	def on_panel_shown(self):
		self.Layout()
		self.SendSizeEvent()
		if self.browser_panel is None:
			self.browser_panel = CefBrowserPanel(self.browser_host)
			self.browser_panel.set_link_callback(self._on_page_link_clicked)
			self.browser_host_sizer.Add(self.browser_panel, 1, wx.EXPAND)
			self.browser_host.Layout()
			self.browser_panel.create_browser()
			wx.CallAfter(self.browser_panel._on_size, None)

			if self._queued_doc_path:
				queued = self._queued_doc_path
				self._queued_doc_path = None
				self._open_doc_file(queued, push_history=True)
			else:
				self.browser_panel.load_html(
					u"<html><body style='font-family:Segoe UI,sans-serif;padding:16px;color:#333;'>"
					u"<h4>Offline Docs Viewer</h4><p>Select a page above to view documentation.</p>"
					u"</body></html>"
				)
		else:
			self.browser_panel.create_browser()
			wx.CallAfter(self.browser_panel._on_size, None)

	def _init_cef_async(self):
		if self.browser_panel is not None:
			return
		self.browser_panel = CefBrowserPanel(self.browser_host)
		self.browser_panel.set_link_callback(self._on_page_link_clicked)
		self.browser_host_sizer.Add(self.browser_panel, 1, wx.EXPAND)
		self.browser_host.Layout()
		self.browser_panel.create_browser()
		wx.CallAfter(self.browser_panel._on_size, None)

		if self._queued_doc_path:
			queued = self._queued_doc_path
			self._queued_doc_path = None
			self._open_doc_file(queued, push_history=True)
		else:
			self.browser_panel.load_html(
				u"<html><body style='font-family:Segoe UI,sans-serif;padding:16px;color:#333;'>"
				u"<h4>Offline Docs Viewer</h4><p>Select a page above to view documentation.</p>"
				u"</body></html>"
			)

	def _on_source_changed(self, event):
		self._load_selected_source()

	def _on_reindex_clicked(self, event):
		root_dir = self._get_active_source_dir()
		index_path = os.path.join(root_dir, u"compiled_index.json")
		self._css_cache.clear()
		if os.path.isfile(index_path):
			try:
				os.remove(index_path)
			except Exception:
				pass
		self._load_selected_source()

	def _load_selected_source(self):
		idx = self.source_choice.GetSelection()
		if idx == wx.NOT_FOUND:
			return
		name = self.source_choice.GetString(idx)
		root_dir = self.doc_sources.get(name, u"")
		index_path = os.path.join(root_dir, u"compiled_index.json")

		if os.path.isfile(index_path):
			with codecs.open(index_path, "r", "utf-8") as f:
				self.pages = json.load(f)
			self.filtered = self.pages
			self._refresh_list()
		elif os.path.isdir(root_dir):
			self.pages = []
			self.filtered = []
			self.results_list.Clear()
			self.results_list.Append(u"Indexing docs & downgrading CSS in background...")
			t = threading.Thread(
				target=self._compile_source_in_thread,
				args=(root_dir,)
			)
			t.daemon = True
			t.start()
		else:
			self.pages = []
			self.filtered = []
			self._refresh_list()

	def _compile_source_in_thread(self, root_dir):
		pages = []
		count = 0
		for dirpath, dirnames, filenames in os.walk(root_dir):
			# Skip heavy non-doc directories
			dirnames[:] = [d for d in dirnames if d.lower() not in (u".git", u"node_modules", u"__pycache__")]

			for fn in filenames:
				full = os.path.join(dirpath, fn)
				low = fn.lower()

				if low.endswith(u".css"):
					try:
						orig_path = full + u".orig"
						if os.path.isfile(orig_path):
							with codecs.open(orig_path, "r", "utf-8", errors="ignore") as f:
								raw_css = f.read()
						else:
							with codecs.open(full, "r", "utf-8", errors="ignore") as f:
								raw_css = f.read()
						compat_css = downgrade_modern_css(raw_css)
						if compat_css != raw_css:
							if not os.path.isfile(orig_path):
								with codecs.open(orig_path, "w", "utf-8") as f:
									f.write(raw_css)
						with codecs.open(full, "w", "utf-8") as f:
							f.write(compat_css)
					except Exception:
						pass
				elif low.endswith((u".html", u".htm")):
					try:
						with codecs.open(full, "r", "utf-8", errors="ignore") as f:
							# Only read first 8 KB since we only keep a 2000-char snippet
							raw_html = f.read(8192)
						parser = _InProcessDocParser()
						parser.feed(raw_html)
						title = html_unescape(u" ".join(parser.title_parts)).strip() or fn
						headings = html_unescape(u" ".join(parser.heading_parts)).strip()
						snippet = html_unescape(u" ".join(parser.text_parts))[:1500]
						rel = os.path.relpath(full, root_dir)
						pages.append({
							"title": title,
							"relPath": rel,
							"fullPath": full,
							"searchText": (title + u" " + rel + u" " + headings + u" " + snippet).lower()
						})
						count += 1
						if count % 250 == 0 and self._get_active_source_dir() == root_dir:
							wx.CallAfter(self._update_index_progress, count)
					except Exception:
						pass

		pages.sort(key=lambda p: p["title"].lower())
		index_path = os.path.join(root_dir, u"compiled_index.json")
		try:
			with codecs.open(index_path, "w", "utf-8") as f:
				json.dump(pages, f, ensure_ascii=False)
		except Exception:
			pass

		if self._get_active_source_dir() == root_dir:
			wx.CallAfter(self._load_selected_source)

	def _update_index_progress(self, count):
		self.results_list.Clear()
		self.results_list.Append(u"Indexed {0} pages so far...".format(count))


	def _refresh_list(self):
		self.results_list.Freeze()
		self.results_list.Clear()
		for item in self.filtered[:500]:
			self.results_list.Append(item.get("title", u""))
		self.results_list.Thaw()

	def _on_search(self, event):
		q = self.search_ctrl.GetValue().strip().lower()
		if not q:
			self.filtered = self.pages
		else:
			terms = q.split()
			self.filtered = [
				p for p in self.pages
				if all(t in p.get("searchText", u"") for t in terms)
			]
		self._refresh_list()

	def _inline_page_stylesheets(self, html_text, full_path, root_dir):
		page_dir = os.path.dirname(full_path)

		def _replace_link(match):
			tag = match.group(0)
			if not re.search(r"""rel\s*=\s*["']?stylesheet["']?""", tag, flags=re.IGNORECASE):
				return tag
			href_m = re.search(r"""href\s*=\s*["']([^"']+)["']""", tag, flags=re.IGNORECASE)
			if not href_m:
				return tag
			href = href_m.group(1).split("?")[0].split("#")[0]
			if href.startswith(("http://", "https://", "data:")):
				return tag

			if href.startswith("/"):
				css_path = os.path.join(root_dir, href.lstrip("/").replace("/", os.sep))
			else:
				css_path = os.path.normpath(os.path.join(page_dir, href.replace("/", os.sep)))

			if os.path.isfile(css_path):
				if css_path not in self._css_cache:
					with codecs.open(css_path, "r", "utf-8", errors="replace") as f:
						self._css_cache[css_path] = downgrade_modern_css(f.read())
				return u"<style>\n" + self._css_cache[css_path] + u"\n</style>"
			return tag

		return re.sub(r"<link\b[^>]*>", _replace_link, html_text, flags=re.IGNORECASE)

	def _open_doc_file(self, full_path, push_history=True):
		if not os.path.isfile(full_path):
			return

		if self.browser_panel is None:
			self._queued_doc_path = full_path
			return

		if push_history:
			self._history = self._history[:self._history_idx + 1]
			self._history.append(full_path)
			self._history_idx = len(self._history) - 1

		root_dir = self._get_active_source_dir()
		rel_path = os.path.relpath(full_path, root_dir)
		self.path_label.SetLabel(rel_path)
		self.Layout()
		self.browser_panel._on_size(None)

		with codecs.open(full_path, "r", "utf-8", errors="replace") as f:
			html_text = f.read()

		html_text = self._inline_page_stylesheets(html_text, full_path, root_dir)
		# Also downgrade inline  blocks embedded inside HTML/custom elements
		html_text = re.sub(
			r"(<style\b[^>]*>)(.*?)(</style>)",
			lambda m: m.group(1) + downgrade_modern_css(m.group(2)) + m.group(3),
			html_text,
			flags=re.IGNORECASE | re.DOTALL
		)

		inject_head = (
			u"<style>\n"
			u"\n"
			u"body > header, .page-header, nav, footer, .top-navigation, .main-menu, "
			u".sidebar, .left-sidebar, .right-sidebar, .toc, .breadcrumbs, .breadcrumb-container, "
			u".page-footer, .article-actions-container, .language-menu, .metadata, "
			u"mdn-placement-sidebar, mdn-placement-bottom, mdn-survey, mdn-sidebar, "
			u"body > header, .page-header, nav, body > footer, .page-footer, .top-navigation, .main-menu, "
			u"aside, .sidebar, .left-sidebar, .right-sidebar, .toc, .breadcrumbs, .breadcrumb-container, "
			u".article-actions-container, .language-menu, .metadata, "
			u"mdn-placement-sidebar, mdn-placement-bottom, mdn-survey, mdn-sidebar { display: none !important; }\n"
			u"body, .page-wrapper, .main-wrapper, main, article, .main-page-content, .page-layout__main { "
			u"display: block !important; position: static !important; float: none !important; "
			u"width: 100% !important; max-width: 100% !important; "
			u"margin: 0 !important; padding: 6px 10px !important; "
			u"box-sizing: border-box !important; overflow-x: hidden !important; }\n"
			u"article header, article h1, article h2, article h3, .section-content { "
			u"display: block !important; position: static !important; "
			u"margin-top: 10px !important; margin-bottom: 10px !important; }\n"
			u".external { padding-right: 0 !important; }\n"
			u".external::after, .external:after { display: none !important; content: none !important; }\n"
			u".code-example, .default-example, .example-container, .interactive, pre, "
			u"[class*=interactive-example].code-example pre { "
			u"display: block !important; position: static !important; float: none !important; "
			u"width: 100% !important; max-width: 100% !important; height: auto !important; "
			u"color: #24292f !important; font-weight: 400 !important; "
			u"background: #f6f8fa !important; border: 1px solid #d0d7de !important; border-radius: 4px !important; "
			u"padding: 10px !important; margin: 10px 0 !important; "
			u"box-sizing: border-box !important; overflow-x: auto !important; }\n"
			u"pre code, .code-example pre code { "
			u"display: block !important; white-space: pre !important; color: #24292f !important; "
			u"font-family: Consolas, monospace !important; font-size: 13px !important; }\n"
			u".table-container, table { "
			u"display: block !important; max-width: 100% !important; "
			u"overflow-x: auto !important; border-collapse: collapse !important; }\n"
			u".notecard, .notecard.note, .notecard.warning, .notecard.experimental, .notecard.deprecated { "
			u"display: block !important; position: static !important; clear: both !important; "
			u"width: 100% !important; box-sizing: border-box !important; "
			u"padding: 10px 14px !important; margin: 12px 0 !important; "
			u"border-left: 4px solid #0060df !important; background: #f2f6ff !important; }\n"
			u".notecard::before, .notecard::after { display: none !important; }\n"
			u".notecard p, .notecard div { display: block !important; position: static !important; "
			u"width: 100% !important; max-width: 100% !important; "
			u"white-space: normal !important; word-break: normal !important; "
			u"overflow-wrap: break-word !important; margin: 0 !important; }\n"
			u"\n"
			u"</style>\n"
		)
		inject_script = (
			u"<script>\n"
			u"(function() {\n"
			u"var menu = document.createElement('div');\n"
			u"menu.id = '__npp_ctx_menu';\n"
			u"menu.style.cssText =`\n"
			u"position:fixed;display:none;z-index:2147483647;background:#fff;color:#222; +\n"
			u"border:1px solid #c8c8c8;border-radius:4px;box-shadow:0 3px 10px rgba(0,0,0,.22); +\n"
			u"padding:4px 0;font:13px 'Segoe UI',sans-serif;min-width:155px;user-select:none;`;\n"

			u"var items = [\n"
			u"{ id: 'cut',       label: 'Cut' },\n"
			u"{ id: 'copy',      label: 'Copy' },\n"
			u"{ id: 'paste',     label: 'Paste' },\n"
			u"{ id: 'delete',    label: 'Delete' },\n"
			u"{ sep: true },\n"
			u"{ id: 'selectall', label: 'Select All' },\n"
			u"{ sep: true },\n"
			u"{ id: 'print',     label: 'Print...' },\n"
			u"{ id: 'devtools',  label: 'Developer Tools' }\n"
			u"];\n"

			u"items.forEach(function(it) {\n"
			u"if (it.sep) {\n"
			u"var hr = document.createElement('div');\n"
			u"hr.style.cssText = 'height:1px;background:#e5e5e5;margin:4px 0;';\n"
			u"menu.appendChild(hr);\n"
			u"} else {\n"
			u"var row = document.createElement('div');\n"
			u"row.textContent = it.label;\n"
			u"row.setAttribute('data-act', it.id);\n"
			u"row.style.cssText = 'padding:5px 14px;cursor:pointer;';\n"
			u"menu.appendChild(row);\n"
			u"}\n"
			u"});\n"
			u"document.body.appendChild(menu);\n"

			u"function hideMenu() { menu.style.display = 'none'; }\n"

			u"menu.addEventListener('mouseover', function(e) {\n"
			u"var r = e.target;\n"
			u"if (r.getAttribute('data-act') && r.getAttribute('data-disabled') !== '1') {\n"
			u"r.style.background = '#e5f3ff';\n"
			u"}\n"
			u"});\n"
			u"menu.addEventListener('mouseout', function(e) {\n"
			u"if (e.target.getAttribute('data-act')) e.target.style.background = 'transparent';\n"
			u"});\n"

			u"menu.addEventListener('mousedown', function(e) {\n"
			u"// Prevent mousedown from clearing the active text selection before click runs\n"
			u"e.preventDefault();\n"
			u"});\n"

			u"menu.addEventListener('click', function(e) {\n"
			u"var act = e.target.getAttribute('data-act');\n"
			u"if (!act || e.target.getAttribute('data-disabled') === '1') return;\n"
			u"hideMenu();\n"

			u"if (act === 'cut')       document.execCommand('cut');\n"
			u"else if (act === 'copy')      document.execCommand('copy');\n"
			u"else if (act === 'paste')     document.execCommand('paste');\n"
			u"else if (act === 'delete')    document.execCommand('delete');\n"
			u"else if (act === 'selectall') document.execCommand('selectAll');\n"
			u"else if (act === 'print')     window.print();\n"
			u"else if (act === 'devtools' && window.pyShowDevTools) window.pyShowDevTools();\n"
			u"});\n"

			u"window.addEventListener('contextmenu', function(e) {\n"
			u"e.preventDefault();\n"
			u"var hasSel = !!(window.getSelection && window.getSelection().toString().length > 0);\n"
			u"var isEditable = e.target && (e.target.isContentEditable || /^(INPUT|TEXTAREA)$/i.test(e.target.tagName));\n"

			u"['cut', 'copy', 'delete'].forEach(function(id) {\n"
			u"var el = menu.querySelector(`[data-act=\"${id}\"]`);\n"
			u"var enabled = (id === 'copy') ? hasSel : (hasSel && isEditable);\n"
			u"el.setAttribute('data-disabled', enabled ? '0' : '1');\n"
			u"el.style.color = enabled ? '#222' : '#999';\n"
			u"el.style.cursor = enabled ? 'pointer' : 'default';\n"
			u"});\n"

			u"var pasteEl = menu.querySelector(`[data-act='paste']`);\n"
			u"pasteEl.setAttribute('data-disabled', isEditable ? '0' : '1');\n"
			u"pasteEl.style.color = isEditable ? '#222' : '#999';\n"
			u"pasteEl.style.cursor = isEditable ? 'pointer' : 'default';\n"

			u"menu.style.display = 'block';\n"
			u"var x = Math.min(e.clientX, Math.max(4, window.innerWidth - menu.offsetWidth - 6));\n"
			u"var y = Math.min(e.clientY, Math.max(4, window.innerHeight - menu.offsetHeight - 6));\n"
			u"menu.style.left = x + 'px';\n"
			u"menu.style.top = y + 'px';\n"
			u"});\n"

			u"window.addEventListener('click', hideMenu);\n"
			u"window.addEventListener('blur', hideMenu);\n"
			u"})();\n"
			u"document.addEventListener('click', function(e) {\n"
			u"  var a = e.target.closest ? e.target.closest('a') : null;\n"
			u"  if (!a) return;\n"
			u"  var href = a.getAttribute('href');\n"
			u"  if (!href || href.charAt(0) === '#') return;\n"
			u"  if (/^(https?:|mailto:|javascript:)/i.test(href)) return;\n"
			u"  e.preventDefault();\n"
			u"  if (window.pyNavigateLink) window.pyNavigateLink(href);\n"
			u"}, true);\n"
 			u"(function() {\n"
			u"document.querySelectorAll('mdn-play-runner').forEach(function(runner) {\n"
			u"var parent = runner.parentElement || document.body;\n"
			u"var htmlCode = parent.querySelector('pre.language-html code, code.language-html');\n"
			u"var cssCode = parent.querySelector('pre.language-css code, code.language-css');\n"
			u"var jsCode = parent.querySelector('pre.language-js code, code.language-js');\n"
			u"if (!htmlCode && !cssCode && !jsCode) return;\n"

			u"var frame = document.createElement('iframe');\n"
			u"frame.style.cssText = 'width:100%;min-height:110px;border:1px solid #d0d7de;border-radius:4px;background:#fff;margin:8px 0;box-sizing:border-box;';\n"
			u"frame.setAttribute('sandbox', 'allow-scripts');\n"
			u"frame.srcdoc = '<!doctype html><html><head><style>' +\n"
			u"(cssCode ? cssCode.textContent : '') +\n"
			u"'</style></head><body style=\"margin:10px;font-family:Segoe UI,sans-serif;\">' +\n"
			u"(htmlCode ? htmlCode.textContent : '') +\n"
			u"'<script>' + (jsCode ? jsCode.textContent : '') + '<\/script></body></html>';\n"

			u"runner.replaceWith(frame);\n"
			u"});\n"
			u"})();"
			u"</script>\n"
		)

		if u"</head>" in html_text.lower():
			html_text = re.sub(r"</head>", lambda m: inject_head + m.group(0), html_text, count=1, flags=re.IGNORECASE)
		else:
			html_text = inject_head + html_text

		html_text = html_text + inject_script
		self._current_doc_path = full_path

		page_url = "file:///" + urllib.pathname2url(os.path.abspath(full_path).encode("utf-8")).lstrip("/")
		self.browser_panel.load_html(html_text, base_url=page_url)

	def _on_select_page(self, event):
		idx = self.results_list.GetSelection()
		if 0 <= idx < len(self.filtered):
			item = self.filtered[idx]
			self._open_doc_file(item.get("fullPath", u""), push_history=True)

	def _on_page_link_clicked(self, href):
		clean_href = href.split("#")[0].split("?")[0]
		if not clean_href:
			return
		root_dir = self._get_active_source_dir()
		cur_dir = os.path.dirname(self._current_doc_path or root_dir)

		if clean_href.startswith("/"):
			target = os.path.join(root_dir, clean_href.lstrip("/").replace("/", os.sep))
		else:
			target = os.path.normpath(os.path.join(cur_dir, clean_href.replace("/", os.sep)))

		if os.path.isdir(target):
			target = os.path.join(target, "index.html")
		elif not os.path.isfile(target) and os.path.isfile(target + ".html"):
			target = target + ".html"

		if os.path.isfile(target):
			self._open_doc_file(target, push_history=True)

	def _on_nav_back(self, event):
		if self._history_idx > 0:
			self._history_idx -= 1
			self._open_doc_file(self._history[self._history_idx], push_history=False)

	def _on_nav_forward(self, event):
		if self._history_idx + 1 < len(self._history):
			self._history_idx += 1
			self._open_doc_file(self._history[self._history_idx], push_history=False)


def show_sidebar(delay_sec=0.0):
	OfflineDocsDockPanel.show_or_focus(delay_sec=delay_sec)


if __name__ == "__main__":
	show_sidebar(delay_sec=0.0)
