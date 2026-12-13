import base64, io, json, os, re, wx
from Npp import notepad, editor, NOTIFICATION, MENUCOMMAND
from npp_dock import NppDockablePanel
from helpers import out_grid_view, grep
from wx import (
	Bitmap, 
	BitmapButton, 
	BoxSizer, 
	CallAfter, 
	CheckBox, 
	Colour, 
	Dialog, 
	Image, 
	ImageList, 
	ListCtrl, 
	Menu, 
	Panel, 
	RadioBox, 
	StaticText, 
	TextCtrl, 
	TextDataObject, 
	TheClipboard
)

COMMENT_REGEX = re.compile(
	r"(?:\/\/|<#|#|\/\*|--)\s*(BOOKMARK|SECTION):\s*((?:[^\r\n*#]|\*(?!\/)|#(?!>))*)",
	re.IGNORECASE
)

ICONS_B64 = {
	"bookmark": "iVBORw0KGgoAAAANSUhEUgAAAAwAAAAMCAYAAABWdVznAAAAAXNSR0IArs4c6QAAAARnQU1BAACxjwv8YQUAAAAJcEhZcwAADsMAAA7DAcdvqGQAAAFBSURBVChThVK/S8NAGH25RiimdBARQRAcHHTSUQpO/gVODv4XWgIWm6GpVgo1WHBwdhRRN1dHi0uWOiloqTa0wVC4/uJ6XuJFghF98PHd3ffe9x33TrFtm09qGgAuQhERQuzDI5n7vT6UluPwVCD4H5RSkGhPH4wxFPaOUC2dBuufIP60EGPOYehF1G88zLgrqJgnMdH3BC7I+WwBD9ce3mgTt/dJTHUysMyqaDSWLCGQGbs7ZVyca2B8FfOpJaS5iqc6wePdBoq5M8mKCBgbgA5ddIcM73QRc+kPdGgSXvsZbOBJVkRQOc5haxtQ2ZW4UgPtro1R7xIL6zXky1nJiggIIShZBaxtLmNWfUHTbWE6M8KBZQS1EIojfNAiPvivYugmVDKB/UMdiURCVr58iAn+QiB4bTR+dZrHvgrQoxSfR8eMDpy8I5cAAAAASUVORK5CYII=",
	"search":   "iVBORw0KGgoAAAANSUhEUgAAABgAAAAYCAYAAADgdz34AAAACXBIWXMAAA7EAAAOxAGVKw4bAAABdklEQVRIx+3VoU9bURQG8F8DrgG5pAKDWermhkJUFTI3QYJpUjk/sz8BgZ2bIRlDLDPDMrmJCWACVQSbKJlZIISxZXTma9K9vL4WQjLDl9zk5dzzfee8e849l3vcAdrYQg+/snqxraBWRa7abOIVHuM79nCcvUW08ACf0MXRTbJu4Qx9dDBb4jObvX58W9OKN0M4QCO2OpbwCDMF/wb2w2lOEq/hY7Iair/AOQZZJ3hSEqQfbm1SQQf59aH4NXawijV8xm8sF7idcFeqAmzhNOdbT+Y7BZ96uuhDSU1OozEWPWzneykZrZb4beCyxL4djX+ijmIBb/L9MwHmSoTmcFViP8bTqgCj+IJveI73uIj9IdaxO4Y3qArwNZcI/uAZ3uEQb5P5OubTlkUsJqmpijzEcgp6iR94jZfprs2bFrkdYmeKC7kZ3+5Im15HoxLFi1aFbo5l9KLdalRUoRHfqUbFnQ+7/zauxz04V4UHpz1puN1jIv4CviFqfyis9vMAAAAASUVORK5CYII=",
	"sort":     "iVBORw0KGgoAAAANSUhEUgAAABgAAAAYCAYAAADgdz34AAAACXBIWXMAAA7EAAAOxAGVKw4bAAAA2ElEQVRIx+2U0Q2CQAyGvxIcwCWM2+hCStzBbZiEDXhiAZX6UpLLBcrJnW/8SZMe0P9vS6+wYyMuQA+MZj1wXfhWgI+ZpApM5FOg2rMiAmFAZWd1CFyBOrEi3drreqWSV+DrPwQkJ/s1gdHeq/lFBXTmrCXvgUQTIc4IZk2R5GZaO9MjM206/Nqq2sm8Cogl50d7OAGDkT9L7iKAI9AZeTtTrQSVxqtFUlrXWns6E4txC4jHaDne1wSeFjAAZyerJiCfrEndphpl9U4QabbeA2+KHgv+jjR8AR+ySqzd1clZAAAAAElFTkSuQmCC",
	"refresh":  "iVBORw0KGgoAAAANSUhEUgAAABgAAAAYCAYAAADgdz34AAAACXBIWXMAAA7EAAAOxAGVKw4bAAABb0lEQVRIx93VPUtcQRQG4EcNsRNiI2ZBQWwi6SSkSREIWFuaysrKyj9g7Z8QLNbGKraCnY2EaBdIl7CJIkSRsBa6KGneYrneq3f9CMQDAzPnvHO+5wz/O/XVwDQwizd4Gd4BPmMTP+9qvIEmOrhCCztZrfA6wTR6VT6DE7SxgskSzGRk7WBnelF+jj1M1MBPBHtex0gj3uxhqEQ+h4US/lDunNyWrmZCrvJ8HpdYqoikHR2V3neS17J8r+IbLlLgjyW4legojWIxF4sFfYc/2McyfuMU0xWOXEXXNVpL+3XTc3zHBgbi4Sne3pDmVnRdo630eLGjLjGa8xRed8lflDzWnegCz27pqnEc4zDnrwX5l6StsrDdBg7woSTcYYzgqCAbwVhqUnRqu26RB2NkHf1d/P7wWsHUKnJVm77HGXbT/0vZn0VWu01vemivIvuR1Qyvp4dWZ1RUUe1R8ejD7p+M6wf9cO77ZX7CL0+a/gIqU3PxAoDTgQAAAABJRU5ErkJggg==",
	"prefs":    "iVBORw0KGgoAAAANSUhEUgAAABgAAAAYCAYAAADgdz34AAAACXBIWXMAAA7EAAAOxAGVKw4bAAABWElEQVRIx8WVsWoCQRCGv4PzBQQRq+CbxDSCV1j4Blpa5AXS5QFSnG8QSKpUYlIL9lqJz6FgvOYuzUSWZXZvTzZkYLjbvZn5Z2b/nYM/liTQ7gnIrL1P4DlWIlugEi3luYtZ6VECm3q6JdAdMAfaxt7YyN6soAQmhl0HeAT6PoClOJ+BV1mXHoAK+ALegIusV67gQ6UNt+rIDt4C9kqWVUAF2vtBYl5lWuNQALlQNQMWsudLaGYC9ICNo9wCuFda+iDfNJ810NXalCsZ5R5SLBT7FyB1ObSVbDIPQKbYmxRXkRLJJGkwboLsUymvSYtcLW3Zhl05GI0VBTBQgg8MJtks2ghxrjKruTg2TXMPg351ajPoEPGi7bU2jSICDF2HthKDC/Aug6xu7ixlMJ6NtVP6MnI7xt7EU8HYukNzGfmN5aQAHGP+0XZKa7YhjmkgwAfwrZzX/8sP7iL3QyTxDqcAAAAASUVORK5CYII=",
}

CONFIG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "comments_bookmarks_config.json")

def b64_to_bitmap(b64_str, size=(16, 16)):
	raw = base64.b64decode(b64_str)
	img = Image(io.BytesIO(raw))
	if size:
		w, h = size
		if img.GetWidth() != w or img.GetHeight() != h:
			img = img.Scale(w, h, wx.IMAGE_QUALITY_HIGH)
	return Bitmap(img)

def get_run_on_startup():
	try:
		with open(CONFIG_PATH, "r") as f:
			return bool(json.load(f).get("run_on_startup", True))
	except Exception:
		return True  # Default: enabled

def set_run_on_startup(enabled):
	try:
		with open(CONFIG_PATH, "w") as f:
			json.dump({"run_on_startup": bool(enabled)}, f, indent=2)
	except Exception:
		pass

def to_str(val):
	text=""
	if isinstance(val, str):
		text = val
	else:
		text = val.decode("utf-8", "replace")


class InsertAtCursorDialog(Dialog):
	def __init__(self, parent, title, choices, default_choice=0, input_label="Value:", default_text=""):
		super(InsertAtCursorDialog, self).__init__(parent, title=title, style=wx.DEFAULT_DIALOG_STYLE)
		sizer = BoxSizer(wx.VERTICAL)

		self.radio_box = RadioBox(
			self,
			label="Select Option",
			choices=choices,
			majorDimension=1,
			style=wx.RA_SPECIFY_COLS
		)
		self.checkbox = CheckBox(self, label="Insert block comment", name="InsertBlockComment")
		self.radio_box.SetSelection(default_choice)

		sizer.Add(self.radio_box, 0, wx.EXPAND | wx.ALL, 8)
		sizer.Add(self.checkbox, 0, wx.EXPAND | wx.ALL, 8)

		# Text input: wx.TE_PROCESS_ENTER intercepts Enter before Windows sends it to the OK button
		sizer.Add(StaticText(self, label=input_label), 0, wx.LEFT | wx.RIGHT, 8)
		self.text_ctrl = TextCtrl(self, value=default_text, style=wx.TE_MULTILINE | wx.TE_PROCESS_ENTER)
		self.text_ctrl.SetMaxLength(255)
		self.text_ctrl.Bind(wx.EVT_TEXT_ENTER, self._on_text_enter)
		sizer.Add(self.text_ctrl, 0, wx.EXPAND | wx.ALL, 8)

		# Return focus to TextCtrl automatically when toggling the checkbox
		self.checkbox.Bind(wx.EVT_CHECKBOX, lambda e: self.text_ctrl.SetFocus())

		# Standard OK / Cancel buttons
		btn_sizer = self.CreateButtonSizer(wx.OK | wx.CANCEL)
		sizer.Add(btn_sizer, 0, wx.EXPAND | wx.BOTTOM | wx.RIGHT, 8)

		self.SetSizerAndFit(sizer)
		self.text_ctrl.SetFocus()

	def _on_text_enter(self, event):
		if self.checkbox.GetValue():
			pass #self.text_ctrl.WriteText("\n")  # Insert newline when block comment is checked
		else:
			self.EndModal(wx.ID_OK)         # Submit immediately when single-line comment

	def get_values(self):
		return (
			self.radio_box.GetSelection(),
			self.radio_box.GetStringSelection(),
			self.checkbox.GetValue(),
			self.text_ctrl.GetValue(),
		)

class CommentBookmarksPanel(NppDockablePanel):
	PANEL_NAME 		= "Comment Bookmarks"
	DOCKING 		= "right"
	DEFAULT_SIZE 	= (280, 500)

	def __init__(self):
		super(CommentBookmarksPanel, self).__init__()
		self.SetDoubleBuffered(True)
		self.SetBackgroundColour(Colour(245, 245, 245))

		self.bookmarks_list 		= []
		self.displayed_items 		= []
		self.btns 			= []
		self.sort_mode 			= "line"
		self.sort_ascending		= True
		self._right_clicked_row 	= None
		self.sort_menu 			= self.create_sort_menu()
		self.prefs_menu 		= self.create_prefs_menu()
		self.context_menu 		= self.create_context_menu()
		self._popup_open 		= [False, False]

		vbox 					= BoxSizer(wx.VERTICAL)
		tbar 					= BoxSizer(wx.HORIZONTAL)

		self.search_input 		= TextCtrl(self, style=wx.TE_PROCESS_ENTER)
		self.search_input.SetHint("Search...")
		tbar.Add(self.search_input, 1, wx.RIGHT | wx.ALIGN_CENTER_VERTICAL, 4)

		btn_specs = [
		("search",  "Search",          self.on_search),
		("sort",    "Sort",            self.on_sort_menu),
		("refresh", "Refresh Entries", self.on_refresh),
		("prefs",   "Preferences",     self.on_prefs_menu),
		]
		for key, tip, handler in btn_specs:
			btn = BitmapButton(
			self,
			bitmap=b64_to_bitmap(ICONS_B64[key], (16, 16)),
			size=(24, 24)
			)
			btn.SetMinSize((24, 24))
			btn.SetMaxSize((24, 24))
			btn.SetToolTip(tip)
			btn.SetCanFocus(False)
			btn.Bind(wx.EVT_BUTTON, handler)
			tbar.Add(btn, 0, wx.LEFT, 2)
			self.btns.append(btn)

		vbox.Add(tbar, 0, wx.ALL | wx.EXPAND, 6)

		self.list_ctrl = ListCtrl( 
			self,
			style=wx.LC_REPORT | wx.LC_SINGLE_SEL | wx.BORDER_SIMPLE
		)
		self.list_ctrl.InsertColumn(0, "Line", width=48)
		self.list_ctrl.InsertColumn(1, "Description", width=160)
		self.list_ctrl.InsertColumn(2, "Tag", width=78)

		vbox.Add(self.list_ctrl, 1, wx.LEFT | wx.RIGHT | wx.BOTTOM | wx.EXPAND, 6)
		self.SetSizer(vbox)

		self.search_input.Bind(wx.EVT_TEXT, self.on_search)
		self.search_input.Bind(wx.EVT_TEXT_ENTER, self.on_search)
		self.list_ctrl.Bind(wx.EVT_LIST_ITEM_ACTIVATED, self.on_item_click)
		self.list_ctrl.Bind(wx.EVT_CONTEXT_MENU, self.on_right_click_context)
		self.Bind(wx.EVT_SIZE, self.on_resize)
		self.Bind(wx.EVT_LEFT_UP, self.on_empty_click)
		self.list_ctrl.Bind(wx.EVT_LEFT_UP, self.on_empty_click)
		self.list_ctrl.Bind(wx.EVT_LIST_COL_CLICK, self.on_column_click)
		self._register_npp_listeners()

	def on_resize(self, event):
		self.Layout()
		self._popup_open = [False, False]
		w = self.list_ctrl.GetClientSize().width
		if w > 140:
			# Resize Description column (1) so Line (0) and Tag (2) stay fixed
			self.list_ctrl.SetColumnWidth(1, w - 126)
		self.list_ctrl.Refresh(eraseBackground=False)

	def _copy_to_clipboard(self, text):
		if wx.TheClipboard.Open():
			wx.TheClipboard.SetData(wx.TextDataObject(str(text)))
			wx.TheClipboard.Close()		

	def _clear_selection_and_blur(self):
		sel = self.list_ctrl.GetFirstSelected()
		while sel != -1:
			self.list_ctrl.SetItemState(sel, 0, wx.LIST_STATE_SELECTED | wx.LIST_STATE_FOCUSED)
			sel = self.list_ctrl.GetNextSelected(sel)
		self._right_clicked_row = None
		self.SetFocus()  # Switch focus to parent panel so item looks blurred

	def on_right_click_context(self, event):
		screen_pos = event.GetPosition()
		idx = wx.NOT_FOUND
		popup_pos = wx.DefaultPosition

		if screen_pos != wx.DefaultPosition:  # Mouse right-click
			client_pos = self.list_ctrl.ScreenToClient(screen_pos)

			if not self.list_ctrl.GetClientRect().Contains(client_pos):
				self._clear_selection_and_blur()
				return

			if len(self.displayed_items) > 0:
				idx, flags = self.list_ctrl.HitTest(client_pos)
		else:  # Keyboard Menu key / Shift+F10
			if len(self.displayed_items) > 0:
				idx = self.list_ctrl.GetFirstSelected()
				if idx != wx.NOT_FOUND:
					self.list_ctrl.EnsureVisible(idx)
					rect = self.list_ctrl.GetItemRect(idx)
					popup_pos = rect.GetBottomLeft()  # Exact (x, bottom) in list_ctrl client coords

		# 3. No valid item (empty space / empty list / nothing selected via keyboard) -> blur
		if idx == wx.NOT_FOUND:
			self._clear_selection_and_blur()
		else:
			self._right_clicked_row = idx
			self.list_ctrl.Select(idx)

		# 4. Enable/disable row-specific items (indices 2..6)
		menu_items = self.context_menu.GetMenuItems()
		has_valid_row = (idx != wx.NOT_FOUND) and (len(self.displayed_items) > 0)
		for i in range(2, len(menu_items)):
			menu_items[i].Enable(has_valid_row)

		self.list_ctrl.PopupMenu(self.context_menu, popup_pos)

	def create_context_menu(self):
		menu = wx.Menu()
		item_specs = [
			(True,			"Refresh list",				self.refresh_bookmarks),
			("custom",		"Add custom bookmark",		self.add_new_item),
			("rm_item",		"Remove bookmark",			self.remove_item),
			("cp_all",		"Copy all cells in row",	self._copy),
			("cp_line",		"Copy line number",			self._copy),
			("cp_desc",		"Copy description",			self._copy),
			("cp_tag",		"Copy tag",					self._copy),
		]
		for mode, label, callback in item_specs:
			item = menu.Append(wx.ID_ANY, label)
			self.Bind(wx.EVT_MENU, lambda e, m=mode, cb=callback: cb(m), item)
		
		return menu

	def add_new_item(self, mode):
		pass

	def remove_item(self, mode):
		pass

	def _copy(self, field):
		idx = self._right_clicked_row
		field = field[3:]
		if idx is None or not (0 <= idx < len(self.displayed_items)):
			return
		items = {k : self.displayed_items[idx][k] for k in ("line", "desc", "tag")}
		items["line"]=str(int(items["line"])+1)
		print(list(items.values()))
		if field == "all":
			text = "\t".join(list(items.values()))
		else:
			text = str(items.get(field, ""))
		self._copy_to_clipboard(text)

	def on_empty_click(self, event):
		self._popup_open = [False, False]
		self.lose_focus(event)
		event.Skip()

	def lose_focus(self, event):
		if not self._popup_open[0] or not self._popup_open[1]:
			self.btns[1].Disable()
			self.btns[3].Disable()
			self.btns[1].Enable()
			self.btns[3].Enable()
		self.SetFocus()
		event.Skip()

	def on_panel_shown(self):
		self.refresh_bookmarks(True)

	def _register_npp_listeners(self):
		notepad.clearCallbacks(self._on_npp_event)
		notepad.callback(self._on_npp_event, [
			NOTIFICATION.BUFFERACTIVATED,
			NOTIFICATION.FILESAVED
		])

	def _on_npp_event(self, args):
		if self.IsShown():
			CallAfter(self.refresh_bookmarks, True)

	def jump_to_line(self, line_index):
		total = editor.getLineCount()
		if line_index < 0 or line_index >= total:
			return
		max_line = total - 1
		screen_offset = 35
		editor.gotoLine(0)
		editor.gotoLine(min(max_line, line_index + screen_offset))
		editor.gotoLine(line_index)
		editor.grabFocus()

	def on_column_click(self, event):
		col = event.GetColumn()  # 0-based column index (e.g., 0=Line, 1=Tag, 2=Description)
		col_map = {0: "line", 1: "desc", 2: "tag"}
		self._set_sort(col_map.get(col))

	def on_item_click(self, event):
		self._popup_open = [False, False]
		idx = event.GetIndex()
		if 0 <= idx < len(self.displayed_items):
			self.jump_to_line(int(self.displayed_items[idx]["line"]))
		self.on_empty_click(event)

	def render_bookmarks(self, items):
		self.displayed_items = items
		self.list_ctrl.Freeze()
		self.list_ctrl.DeleteAllItems()
		if not items:
			row = self.list_ctrl.InsertItem(0, 	"")
			self.list_ctrl.SetItem(row, 1, 		"No special comments found.")
			self.list_ctrl.Thaw()
			return

		for i, bm in enumerate(items):
			row = self.list_ctrl.InsertItem(i, 	"{}".format(str(int(bm["line"]) + 1)))
			self.list_ctrl.SetItem(row, 1, 		"{}".format(bm["desc"]))
			self.list_ctrl.SetItem(row, 2, 		"[{}]".format(bm["tag"]))
			if bm["tag"] == "SECTION":
				self.list_ctrl.SetItemTextColour(row, Colour(0, 102, 204))
		self.list_ctrl.Thaw()

	def refresh_bookmarks(self, force_rescan=True):
		self.search_input.ChangeValue("")
		if force_rescan or not self.bookmarks_list:
			self.bookmarks_list = []
			text = str(editor.getText())
			for i, line_text in enumerate(text.splitlines()):
				match = COMMENT_REGEX.search(line_text)
				if match:
					tag = match.group(1).upper()
					desc = (match.group(2) or "").strip()
					self.bookmarks_list.append({
						"line": 				"{}".format(i),
						"tag": 					"{}".format(tag),
						"desc": 				"{}".format(desc),
						"search_text": 			"{} line {} {}".format(tag.lower(), i + 1, desc.lower())
					})
		self._apply_sort()
		self.render_bookmarks(self.bookmarks_list)

	def _apply_sort(self):
		rev = not self.sort_ascending
		if self.sort_mode == "line":
			self.bookmarks_list.sort(key=lambda b: int(b["line"]), reverse=rev)
		elif self.sort_mode == "tag":
			self.bookmarks_list.sort(key=lambda b: (b["tag"], int(b["line"])), reverse=rev)
		elif self.sort_mode == "desc":
			self.bookmarks_list.sort(key=lambda b: b["desc"].lower(), reverse=rev)

	def on_search(self, event):
		self._popup_open = [False, False]
		query = self.search_input.GetValue().strip().lower()
		if not query:
			self.render_bookmarks(self.bookmarks_list)
			return
		words = query.split()
		filtered = [
			bm for bm in self.bookmarks_list
			if all(w in bm["search_text"] for w in words)
		]
		self.render_bookmarks(filtered)

	def create_sort_menu(self):
		menu = Menu()
		modes = [
			("line", 	"Sort by Line Number"),
			("tag",  	"Sort by Tag (BOOKMARK / SECTION)"),
			("desc", 	"Sort Alphabetically"),
		]
		for mode, label in modes:
			item = menu.AppendRadioItem(wx.ID_ANY, label)
			if self.sort_mode == mode:
				item.Check(True)
			self.Bind(wx.EVT_MENU, lambda e, m=mode: self._set_sort(m), item)
		return menu

	def on_sort_menu(self, event):
		btn = event.GetEventObject()
		if not self._popup_open[0]:
			self.lose_focus(event)
			self._popup_open = [True, False]
			btn.PopupMenu(self.sort_menu, (0, btn.GetSize().height))
		else:
			self._popup_open = [False, False]
			self.lose_focus(event)

	def on_refresh(self, event):
		self._popup_open = [False, False]
		self.refresh_bookmarks(True)
		self.lose_focus(event)

	def _set_sort(self, mode):
		self.sort_mode = mode
		self.sort_ascending = False if self.sort_ascending == True else True
		self._apply_sort()
		self.on_search(None)
		self._popup_open = [False, False]

	def create_prefs_menu(self):
		menu = Menu()
		item_startup = menu.AppendCheckItem(wx.ID_ANY, "Run on Startup")
		item_startup.Check(get_run_on_startup())
		menu.AppendSeparator()
		item1 = menu.Append(wx.ID_ANY, 		"Force Rescan Current File")
		item2 = menu.Append(wx.ID_ANY, 		"Insert Bookmark at Cursor")
		item3 = menu.Append(wx.ID_ANY, 		"Copy All Bookmarks to Clipboard")
		self.Bind(wx.EVT_MENU, self._toggle_run_on_startup, item_startup)
		self.Bind(wx.EVT_MENU, lambda e: self.refresh_bookmarks(True), item1)
		self.Bind(wx.EVT_MENU, self.insert_at_cursor, item2)
		self.Bind(wx.EVT_MENU, self._copy_all, item3)
		return menu

	def on_prefs_menu(self, event):
		btn = event.GetEventObject()
		if not self._popup_open[1]:
			self._popup_open = [False, True]
			self.lose_focus(event)
			btn.PopupMenu(self.prefs_menu, (0, btn.GetSize().height))
		else:
			self._popup_open = [False, False]
			self.lose_focus(event)

	def insert_at_cursor(self, event):
		insert_bookmark_at_cursor(self)

	def _toggle_run_on_startup(self, event):
		set_run_on_startup(event.IsChecked())

	def _copy_all(self, event):
		lines = ["[%s] Line %d: %s" % (b["tag"], b["line"] + 1, b["desc"]) for b in self.bookmarks_list]
		if TheClipboard.Open():
			TheClipboard.SetData(TextDataObject(u"\r\n".join(lines)))
			TheClipboard.Close()

def show_sidebar(delay_sec=0.0):
	CommentBookmarksPanel.show_or_focus(delay_sec=delay_sec)

# def insert_bookmark_at_cursor(parent=None):
	# dlg = InsertAtCursorDialog(parent, "Bookmark Options", ["BOOKMARK", "SECTION"])
	# if dlg.ShowModal() == wx.ID_OK:
		# ext = os.path.splitext(notepad.getCurrentFilename())[1].lower()
		# if (ext in [str(i) for i in COMMENT_RULES]):
			# idx, label, block, text = dlg.get_values()
			# comment_type=""
			# if block:
				# if len(COMMENT_RULES[ext]["block"]) >= 1:
					# comment_type=COMMENT_RULES[ext]["block"]
				# else: 
					# comment_type=[COMMENT_RULES[ext]["single"][0],""]
			# elif not block:
				# if len(COMMENT_RULES[ext]["single"]) >= 1:
					# comment_type=[COMMENT_RULES[ext]["single"][0],""]
			# editor.replaceSel("{} {}: {} {}".format(comment_type[0], label, text, comment_type[1]))
			# editor.grabFocus()
	# dlg.Destroy()

def insert_bookmark_at_cursor(parent=None):
	dlg = InsertAtCursorDialog(parent, "Bookmark Options", ["BOOKMARK", "SECTION"])
	if dlg.ShowModal() == wx.ID_OK:
		idx, label, block, text = dlg.get_values()
		raw_text = "{}: {}".format(label, str(text.encode("utf-8"))) if str(text.encode("utf-8")) else label
		# 1. Insert the raw text at the current cursor/selection and select it
		start_pos = editor.getSelectionStart()
		editor.replaceSel(raw_text)
		raw_bytes = raw_text if isinstance(raw_text, bytes) else raw_text.encode("utf-8")
		end_pos = start_pos + len(raw_bytes)
		editor.setSel(start_pos, end_pos)

		# 2. Let Notepad++ apply either stream/block comment or single-line comment natively
		if block:
			notepad.menuCommand(MENUCOMMAND.EDIT_STREAM_COMMENT)
		else:
			notepad.menuCommand(MENUCOMMAND.EDIT_BLOCK_COMMENT_SET)

		editor.grabFocus()
	dlg.Destroy()

if __name__ == "__main__":
	show_sidebar(delay_sec=0.0)
	pass
