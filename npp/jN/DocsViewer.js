(function() {
	UserJN.require("NPPUI.js");

	var _fso = (typeof fso !== "undefined" && fso) ? fso : new ActiveXObject("Scripting.FileSystemObject");

	var DocsViewer = {
		docsRootDir: _fso.BuildPath(UserJN.baseDir, "docs"),
		pages: [],
		panel: null,
		searchBox: null,
		listView: null,
		webFrame: null,

		ensureDocsDir: function() {
			if (!_fso.FolderExists(this.docsRootDir)) {
				_fso.CreateFolder(this.docsRootDir);
			}
		},

		readTextHead: function(filePath, maxChars) {
			try {
				var stream = new ActiveXObject("ADODB.Stream");
				stream.Type = 2; // adTypeText
				stream.Charset = "utf-8";
				stream.Open();
				stream.LoadFromFile(filePath);
				var text = stream.ReadText(maxChars || 4096);
				stream.Close();
				return text;
			} catch (e) {
				return "";
			}
		},

		extractPageTitle: function(htmlHead, fallbackName) {
			var m = /<title[^>]*>([\s\S]*?)<\/title>/i.exec(htmlHead);
			if (!m) m = /<h1[^>]*>([\s\S]*?)<\/h1>/i.exec(htmlHead);
			if (m && m[1]) {
				return m[1].replace(/<[^>]+>/g, "").replace(/\s+/g, " ").replace(/^\s+|\s+$/g, "");
			}
			return fallbackName;
		},

		scanFolderRecursive: function(folderPath, baseLen) {
			var folder = _fso.GetFolder(folderPath);

			var files = new Enumerator(folder.Files);
			for (; !files.atEnd(); files.moveNext()) {
				var file = files.item();
				if (/\.html?$/i.test(file.Name)) {
					var relPath = file.Path.substring(baseLen).replace(/^[\\/]+/, "");
					var head = this.readTextHead(file.Path, 4096);
					var title = this.extractPageTitle(head, file.Name);

					this.pages.push({
						title: title,
						relPath: relPath,
						fullPath: file.Path,
						searchText: (title + " " + relPath).toLowerCase()
					});
				}
			}

			var subFolders = new Enumerator(folder.SubFolders);
			for (; !subFolders.atEnd(); subFolders.moveNext()) {
				this.scanFolderRecursive(subFolders.item().Path, baseLen);
			}
		},

		reindexDocs: function() {
			this.ensureDocsDir();
			this.pages = [];
			this.scanFolderRecursive(this.docsRootDir, this.docsRootDir.length);
			this.pages.sort(function(a, b) {
				return a.title.toLowerCase() < b.title.toLowerCase() ? -1 : 1;
			});
			this.renderList(this.pages);
		},

		renderList: function(items) {
			var self = this;
			this.listView.clear();

			if (items.length === 0) {
				this.listView.showEmpty();
				return;
			}

			for (var i = 0; i < items.length; i++) {
				(function(page) {
					self.listView.addItem(function(row) {
						new NPPUI.Label(row, page.title + "\n", "doc-title");
						new NPPUI.Label(row, page.relPath, "doc-path");
					}).on("click", function() {
						self.webFrame.loadFile(page.fullPath);
					});
				})(items[i]);
			}
		},

		filterPages: function() {
			var q = this.searchBox.getValue().replace(/^\s+|\s+$/g, "").toLowerCase();
			if (!q) {
				this.renderList(this.pages);
				return;
			}
			var words = q.split(/\s+/);
			var filtered = [];
			for (var i = 0; i < this.pages.length; i++) {
				var text = this.pages[i].searchText;
				var ok = true;
				for (var w = 0; w < words.length; w++) {
					if (text.indexOf(words[w]) === -1) { ok = false; break; }
				}
				if (ok) filtered.push(this.pages[i]);
			}
			this.renderList(filtered);
		},

		toggleViewer: function() {
			if (this.panel) {
				this.panel.toggle();
				return;
			}

			var self = this;
			this.panel = new NPPUI.DockPanel({
				dockable: { name: "Offline Docs Viewer", docking: "bottom" },
				css: ".doc-title { font-weight: bold; color: #222; display: block; }" +
				     ".doc-path { font-size: 10px; color: #777; }"
			});

			// Top Toolbar
			var toolbar = new NPPUI.HBox(this.panel);
			this.searchBox = new NPPUI.TextBox(toolbar, "Filter offline docs...").on("keyup", function() {
				self.filterPages();
			});

			new NPPUI.IconButton(toolbar, "icons/refresh.png", "Re-index Docs Folder").on("click", function() {
				self.reindexDocs();
			});

			// Split View: Left TOC List | Right Sandboxed WebFrame
			var split = new NPPUI.SplitPane(this.panel);
			this.listView = new NPPUI.ListView(split.left, "No HTML docs found in jN\\docs.");
			this.webFrame = new NPPUI.WebFrame(split.right);

			// Optional: inject clean reader overrides once each page loads
			this.webFrame.on("load", function() {
				self.webFrame.injectCss("nav, .cookie-banner, #sidebar { display: none !important; }");
			});
			
			this.webFrame.onSearch(function(query) {
				self.searchBox.setValue(query);
				self.filterPages();
			});


			this.reindexDocs();
		}
	};

	var docsMenu = Editor.addMenu("Docs");
	docsMenu.addItem({
		text: "Toggle Offline Docs Viewer",
		cmd: function() { DocsViewer.toggleViewer(); }
	});
})();
