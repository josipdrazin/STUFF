import re, inspect, wx, fnmatch, mimetypes, base64, os

def to_str(val):
    if isinstance(val, unicode):
        return val.encode("utf-8", "replace")
    if isinstance(val, str):
        return val
    return str(val)


def to_unicode(val):
    if isinstance(val, unicode):
        return val
    if isinstance(val, str):
        return val.decode("utf-8", "replace")
    return unicode(val)

	
def get_keys(x):
	print("\n".join([f for f in dir(x)]))

def grep(pattern, text, ignore_case = False, line_numbers = True):
	flags = re.IGNORECASE if ignore_case else 0
	rx = re.compile(fnmatch.translate(pattern), flags)

	# Accept either a single multi-line string or an iterable of lines (like file.readlines())
	lines = text.splitlines() if isinstance(text, str) else text

	results = []
	for line_num, line in enumerate(lines, start=1):
		clean_line = line.rstrip("\r\n")
		if rx.search(clean_line):
			results.append("{}:{}".format(line_num, clean_line) if line_numbers else clean_line)

	return "\n".join(results)


class VirtualGridList(wx.ListCtrl):
	def __init__(self, parent, columns):
		super(VirtualGridList, self).__init__(
			parent,
			style=wx.LC_REPORT | wx.LC_VIRTUAL | wx.BORDER_SIMPLE
		)
		self.rows = []
		for idx, col_name in enumerate(columns):
			width = 200 if idx == 0 else (120 if idx == 1 else 320)
			self.InsertColumn(idx, col_name, width=width)

	def set_rows(self, rows):
		self.rows = rows
		self.SetItemCount(len(rows))
		if len(rows) > 0:
			self.RefreshItems(0, min(len(rows) - 1, 50))
		else:
			self.Refresh()

	def OnGetItemText(self, item, col):
		if 0 <= item < len(self.rows):
			return str(self.rows[item][col])
		return ""


class OutGridViewDialog(wx.Frame):
	def __init__(self, rows, columns, title="Out-GridView"):
		super(OutGridViewDialog, self).__init__(None, title=title, size=(680, 440))
		self.all_rows = rows
		self.sort_col = 0
		self.sort_asc = True
		self._right_clicked_row = None
		panel = wx.Panel(self)
		vbox = wx.BoxSizer(wx.VERTICAL)
		self.search_ctrl = wx.TextCtrl(panel)
		self.search_ctrl.SetHint("Filter items (space-separated words)...")
		vbox.Add(self.search_ctrl, 0, wx.ALL | wx.EXPAND, 6)
		self.list_ctrl = VirtualGridList(panel, columns)
		vbox.Add(self.list_ctrl, 1, wx.LEFT | wx.RIGHT | wx.BOTTOM | wx.EXPAND, 6)
		panel.SetSizer(vbox)
		self.search_ctrl.Bind(wx.EVT_TEXT, self._on_filter)
		self.list_ctrl.Bind(wx.EVT_LIST_COL_CLICK, self._on_col_click)
		self.list_ctrl.Bind(wx.EVT_LIST_ITEM_RIGHT_CLICK, self._on_right_click)
		self.Bind(wx.EVT_CHAR_HOOK, self._on_key)

		self.list_ctrl.set_rows(self.all_rows)
		self.Centre()
		self.Show()
		self.search_ctrl.SetFocus()

	def _copy_to_clipboard(self, text):
		if wx.TheClipboard.Open():
			wx.TheClipboard.SetData(wx.TextDataObject(str(text)))
			wx.TheClipboard.Close()

	def _on_right_click(self, event):
		idx = event.GetIndex()
		if idx < 0 or idx >= len(self.list_ctrl.rows):
			return
		self._right_clicked_row = self.list_ctrl.rows[idx]

		menu = wx.Menu()
		item1 = menu.Append(wx.ID_ANY, "Copy all cells in row")
		item2 = menu.Append(wx.ID_ANY, "Copy name")
		item3 = menu.Append(wx.ID_ANY, "Copy value")

		self.Bind(wx.EVT_MENU, self._copy_all, item1)
		self.Bind(wx.EVT_MENU, self._copy_name, item2)
		self.Bind(wx.EVT_MENU, self._copy_value, item3)

		self.PopupMenu(menu)
		menu.Destroy()

	def _copy_all(self, event):
		row = self._right_clicked_row
		self._copy_to_clipboard("\t".join(str(row[i]) for i in range(len(row)-1)))

	def _copy_name(self, event):
		self._copy_to_clipboard(self._right_clicked_row[0])

	def _copy_value(self, event):
		self._copy_to_clipboard(self._right_clicked_row[2])


	def _on_key(self, event):
		if event.GetKeyCode() == wx.WXK_ESCAPE:
			self.Close()
		else:
			event.Skip()

	def _on_filter(self, event):
		q = self.search_ctrl.GetValue().strip().lower()
		if not q:
			self.list_ctrl.set_rows(self.all_rows)
			return
		words = q.split()
		filtered = [
			row for row in self.all_rows
			if all(w in row[3] for w in words)  # Pre-cached lowercase search string!
		]
		self.list_ctrl.set_rows(filtered)

	def _on_col_click(self, event):
		col = event.GetColumn()
		if self.sort_col == col:
			self.sort_asc = not self.sort_asc
		else:
			self.sort_col = col
			self.sort_asc = True

		def sort_key(row):
			val = row[col]
			try:
				return (0, float(val))
			except Exception:
				return (1, str(val).lower())

		self.all_rows.sort(key=sort_key, reverse=not self.sort_asc)
		self._on_filter(None)


def out_grid_view(data, title=None):
	rows = []
	columns = ["Name", "Type", "Value"]

	if isinstance(data, dict):
		columns = ["Key", "Type", "Value"]
		for k, v in data.items():
			s_k, s_t, s_v = str(k), type(v).__name__, repr(v)[:200]
			rows.append((s_k, s_t, s_v, "{} {} {}".format(s_k, s_t, s_v).lower()))
	elif isinstance(data, (list, tuple, set)):
		columns = ["Index", "Type", "Value"]
		for i, item in enumerate(data):
			s_i, s_t, s_v = str(i), type(item).__name__, str(item)[:200]
			rows.append((s_i, s_t, s_v, "{} {} {}".format(s_i, s_t, s_v).lower()))
	else:
		for name in dir(data):
			try:
				val = getattr(data, name)
				t_name = type(val).__name__
				preview = repr(val)[:200] if not inspect.isclass(val) and not inspect.isfunction(val) else str(val)
			except Exception as ex:
				t_name = "Error"
				preview = str(ex)
			rows.append((name, t_name, preview, "{} {} {}".format(name, t_name, preview).lower()))

	dlg_title = title or "Out-GridView ({} items)".format(len(rows))
	
	app = wx.GetApp()
	if app is None:
		app = wx.App(False)  # False prevents wx from redirecting stdout/stderr
		OutGridViewDialog(rows, columns, dlg_title)
		app.MainLoop()
	else:
		wx.CallAfter(OutGridViewDialog, rows, columns, dlg_title)

	wx.CallAfter(OutGridViewDialog, rows, columns, dlg_title)


def write_at_cursor(string):
	start_pos = editor.getSelectionStart()
	editor.replaceSel(string)
	end_pos = start_pos + len(string)
	editor.setSel(end_pos, end_pos)
	editor.grabFocus()

def encode_image(img_path):
	f=open(img_path, "rb")
	mime = mimetypes.guess_type(os.path.basename(img_path))[0] or "image/png"
	b64 = base64.b64encode(f.read()).decode("ascii")
	f.close()
	s = "data:{};base64,{}".format(mime,b64)
	return s
