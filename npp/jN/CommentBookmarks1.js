(function() {
	UserJN.require("NPPUI.js");

	function getKeys(x) {
		var arr = [];
		for (var i in x) {
			arr.push(i);
		}
		return arr;
	}function getValues(x) {
		var arr = [];
		for (var i in x) {
			arr.push(x[i]);
		}
		return arr;
	}
	
	function Set(items) {
		this._items = [];
		this._map = {};
		if (items) {
			for (var i = 0; i < items.length; i++) {
				this.add(items[i]);
			}
		}
	}

	Set.prototype._key = function(val) {
		return (typeof val) + ":" + String(val);
	};

	Set.prototype.add = function(val) {
		var k = this._key(val);
		if (!this._map.hasOwnProperty(k)) {
			this._map[k] = true;
			this._items.push(val);
		}
		return this;
	};

	Set.prototype.has = function(val) {
		return this._map.hasOwnProperty(this._key(val));
	};

	Set.prototype.remove = function(val) {
		var k = this._key(val);
		if (!this._map.hasOwnProperty(k)) return false;
		delete this._map[k];
		for (var i = 0; i < this._items.length; i++) {
			if (this._items[i] === val) {
				this._items.splice(i, 1);
				break;
			}
		}
		return true;
	};

	// Filter using a predicate function: set.filter(function(item, index) { return ...; })
	Set.prototype.filter = function(predicate, ctx) {
		var out = new Set();
		for (var i = 0; i < this._items.length; i++) {
			if (predicate.call(ctx, this._items[i], i, this)) {
				out.add(this._items[i]);
			}
		}
		return out;
	};

	// Grep using a RegExp, substring, or predicate function
	Set.prototype.grep = function(pattern, invert) {
		var isRegex = (pattern instanceof RegExp);
		var isFn = (typeof pattern === "function");
		var query = (!isRegex && !isFn) ? String(pattern).toLowerCase() : "";

		return this.filter(function(item) {
			var matched = false;
			if (isFn) {
				matched = !!pattern(item);
			} else if (isRegex) {
				pattern.lastIndex = 0; // Reset stateful /g regexes
				matched = pattern.test(String(item));
			} else {
				matched = (String(item).toLowerCase().indexOf(query) !== -1);
			}
			return invert ? !matched : matched;
		});
	};

	Set.prototype.toArray = function() {
		return this._items.slice(0);
	};

	var CommentBookmarks = {
		name: "",
		COMMENT_REGEX: /(?:\/\/|<#|#|\/\*|--)\s*(BOOKMARK|SECTION):\s*((?:[^\r\n*#]|\*(?!\/)|#(?!>))*)/i,
		bookmarksList: [],
		sortAscending: true,
		panel: null,
		gridView: null,
		searchBox: null,
		listView: null,
		defaultView: [],
		_menus: [],
		runOnStartup: true,
		_sort_mode: "line",
		_popup_open: [false, false],

		jumpToLine: function (lineIndex) {
			var view = Editor.currentView;
			if (!view || lineIndex >= view.lines.count) return;
			var maxLine = view.lines.count - 1;
			view.line = 0;
			view.line = Math.min(maxLine, lineIndex + 35);
			view.line = lineIndex;
		},

		renderBookmarks: function(items) {
			var rows = [];
			if (items.length===0) {
				rows.push({
					line: 0,
					displayLine: "",
					tag: "",
					desc: "No special comments found."
				});
				this.defaultView[0].setData(rows);
				return;
			}
			
			for (var i = 0; i < items.length; i++) {
				var bm = items[i];
				rows.push({
					line: bm.line,			// kept 0-indexed for self.jumpToLine(bm.line)
					displayLine: bm.line + 1,	// shown 1-indexed in the "Line" column (and sorts numerically!)
					tag: "[" + bm.tag + "]",
					desc: bm.desc
				});
			}
			this.defaultView[0].setData(rows);
		},

		refreshBookmarks: function (forceRescan) {
			if (!this.gridView) return;
			this.searchBox.setValue("");

			if (forceRescan || this.bookmarksList.length === 0) {
				this.bookmarksList = [];
				var view = Editor.currentView;
				if (!view) return;

				var count = view.lines.count;
				for (var i = 0; i < count; i++) {
					var match = this.COMMENT_REGEX.exec(view.lines.get(i).text);
					if (match) {
						var tag = match[1].toUpperCase();
						var desc = (match[2] || "").replace(/^\s+|\s+$/g, "");
						this.bookmarksList.push({
							line: i,
							tag: tag,
							desc: desc,
							searchText: (tag + " line " + (i + 1) + " " + desc).toLowerCase()
						});
					}
				}
			}
			this.renderBookmarks(this.bookmarksList);
		},

		filterBookmarks: function () {
			var query = this.searchBox.getValue().replace(/^\s+|\s+$/g, "").toLowerCase();
			if (!query) {
				this.renderBookmarks(this.bookmarksList);
				return;
			}

			var words = query.split(/\s+/);
			var filtered = [];
			for (var i = 0; i < this.bookmarksList.length; i++) {
				var text = this.bookmarksList[i].searchText;
				var match = true;
				for (var w = 0; w < words.length; w++) {
					if (text.indexOf(words[w]) === -1) {
						match = false;
						break;
					}
				}
				if (match) filtered.push(this.bookmarksList[i]);
			}
			this.renderBookmarks(filtered);
		},

		setSortMode: function(mode) {
			this._sort_mode=mode;
			this.sortAscending=!this.sortAscending;
			NPPUI.sortBy(this.bookmarksList, mode, this.sortAscending);
			this.renderBookmarks(this.bookmarksList);
		},
		
		resetPopupMenu: function(exceptMenu) {
			if (!this._menus) return;
			for (var i = 0; i < this._menus.length; i++) {
				var m = this._menus[i];
				if (m && m !== exceptMenu) {
					m.hide();
					m.visible=false;
				}
				else if (exceptMenu === this.panel && m.visible) {m.hide();}
			}
		},
		
		toggle: function(x) {
			if (x in this._menus && x.visible){
				x.visible=false;
			}
			x.toggle();
		},

		toggleSidePanel: function () {
			if (this.panel && this.panel._doc.title === this.name) {
				this.panel.toggle();
				return;
			}

			var self = this;
			this.panel = new NPPUI.DockPanel({
				dockable: { name: "Comment Bookmarks", docking: "right" },
				css: ".bm-tag { font-size: 10px; color: #0066cc; font-weight: bold; }" +
				     ".bm-line { color: #666; font-weight: bold; display: block; }"
			});
			
			
			this.name = this.panel._doc.title;

			// Build Toolbar
			var toolbar = new NPPUI.HBox(this.panel);
			this.searchBox = new NPPUI.TextBox(toolbar, "Search...").on("keyup", function () {
				self.filterBookmarks();
			});

			new NPPUI.IconButton(toolbar, "icons/search-24x24.png", "Search").on("click", function () {
				self.filterBookmarks();
			});
			
			var sortMenu = new NPPUI.PopupMenu(this.panel);
			sortMenu.addRadioItem("Sort by Line Number", "bmSortKey", true, function() {
				self.setSortMode("line");
			});
			sortMenu.addRadioItem("Sort by Tag", "bmSortKey", false, function() {
				self.setSortMode("tag");
			});
			sortMenu.addRadioItem("Sort Alphabetically", "bmSortKey", false, function() {
				self.setSortMode("desc");
			});
			self._menus.push(sortMenu);

			new NPPUI.IconButton(toolbar, "icons/sort-24x24.png", "Sort by Line").on("click", function (btn,e) {
				var evt = e || self.panel._doc.parentWindow.event;
				if (evt) {
					if (evt.stopPropagation) evt.stopPropagation();
					evt.cancelBubble = true;
				}
				sortMenu.toggle();
			});

			new NPPUI.IconButton(toolbar, "icons/refresh-24x24.png", "Refresh").on("click", function () {
				self.refreshBookmarks(true);
			});

			// Build Popup Menu attached to Toolbar
			var prefsMenu = new NPPUI.PopupMenu(this.panel);
			prefsMenu.addCheckboxItem("Run on Startup", true, function() {
				self.runOnStartup = !self.runOnStartup;
			});
			prefsMenu.addCheckboxItem("Use ListView", false, function() {
				self.defaultView[0].hide();
				self.defaultView.push(self.defaultView.shift());
				self.defaultView[0].show();
				self.renderBookmarks(self.bookmarksList);
			});
			prefsMenu.addItem("Rescan Current File", function () { self.refreshBookmarks(true); });
			prefsMenu.addItem("Clear Search", function () { self.searchBox.setValue(""); self.filterBookmarks(); });
			self._menus.push(prefsMenu);

			new NPPUI.IconButton(toolbar, "icons/prefs-24x24.png", "Preferences").on("click", function (btn,e) {
				var evt = e || self.panel._doc.parentWindow.event;
				if (evt) {
					if (evt.stopPropagation) evt.stopPropagation();
					evt.cancelBubble = true;
				}
				prefsMenu.toggle();
			});

			// Build Bookmarks List
			
			this.gridView = new NPPUI.GridView(this.panel, {
				height: Math.max(80, this.panel._node.parentNode.clientHeight - toolbar._node.parentNode.clientHeight) + "px",
				filterBox: this.searchBox,
				placeholder: "Filter bookmarks...",
				columns: { "Line": "displayLine", "Description": "desc", "Tag": "tag" },
				multiSelect: false,
				onSelect: function(selected) {
					if (selected.length > 0) {
						self.jumpToLine(selected[0].line); // uses original 0-based bm.line
					}
				},
				onSubmit: function(selected) {
					if (selected.length > 0) {
						self.jumpToLine(selected[0].line);
					}
				}
			});
			this.defaultView.push(this.gridView);

			this.listView = new NPPUI.ListView(this.panel, "No special comments found.");
			this.defaultView.push(this.listView);
			
			var defaultViewContextMenu = new NPPUI.PopupMenu(this.panel);
			defaultViewContextMenu.addItem("Refresh", function () { self.refreshBookmarks(true); });
			defaultViewContextMenu.addItem("Add new item", function () {  });
			this.defaultView[0].on("contextmenu", function(btn,e){
				var evt = e || self.panel._doc.parentWindow.event;
				if (evt) {
					evt.preventDefault();
					if (evt.stopPropagation) evt.stopPropagation();
					evt.cancelBubble = true;
					defaultViewContextMenu.toggle();
					var minY = (self.defaultView[0]._node.parentNode.clientHeight-self.defaultView[0]._node.clientHeight)+24;
					var minX = (self.defaultView[0]._node.parentNode.clientWidth-self.defaultView[0]._node.clientWidth);
					defaultViewContextMenu._node.style.top=Math.max(minY,e.clientY-defaultViewContextMenu._node.offsetHeight)+"px";
					defaultViewContextMenu._node.style.left=Math.max(minX,e.clientX-defaultViewContextMenu._node.offsetWidth)+"px";
				}
				
			});
			
			this.searchBox.on("contextmenu", function(btn,e){
				var evt = e || self.panel._doc.parentWindow.event;
				if (evt) {
					//evt.preventDefault();
					if (evt.stopPropagation) evt.stopPropagation();
					evt.cancelBubble = true;
				}
				
			});

			this.refreshBookmarks(true);
		}
		
	};

	// Add Notepad++ Menu item to toggle the panel anytime
	var nppMenu = Editor.addMenu("Bookmarks");
	nppMenu.addItem({
		text: "Toggle Comment Bookmarks",
		cmd: function () { CommentBookmarks.toggleSidePanel(); }
	});
	CommentBookmarks.toggleSidePanel();
	
	Editor.setListener({
		BUFFERACTIVATED: function () { if (CommentBookmarks.panel && (String(CommentBookmarks.panel._isVisible)==="true")) CommentBookmarks.refreshBookmarks(true); },
		FILESAVED: function () { if (CommentBookmarks.panel && (String(CommentBookmarks.panel._isVisible)==="true")) CommentBookmarks.refreshBookmarks(true); }
	});

	

})();