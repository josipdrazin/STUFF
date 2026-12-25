/*  Visit my other projects on github  */
/* https://github.com/josipdrazin/html-slideshow-builder */
/* https://github.com/josipdrazin/npp-edge-dock */
/* https://github.com/josipdrazin/jn-npp-ui */
/* https://github.com/josipdrazin/npui-json-inspector */
/* https://github.com/josipdrazin/npui-outliner-ext */

function createEl(doc, tag, props, children) {
	var node = doc.createElement(tag);
	var key, i, child;

	if (props) {
		for (key in props) {
			if (props.hasOwnProperty(key)) {
				if (key.indexOf("on") === 0) {
					node[key] = props[key];
				} else if (key === "class" || key === "className") {
					node.className = props[key];
				} else if (key === "style" && typeof props[key] === "string") {
					node.style.cssText = props[key];
				} else {
					node.setAttribute(key, props[key]);
				}
			}
		}
	}

	if (children) {
		for (i = 0; i < children.length; i++) {
			child = children[i];
			if (child == null) continue; // safely skip null/undefined
			node.appendChild(
				(typeof child === "string" || typeof child === "number")
					? doc.createTextNode(child)
					: child
			);
		}
	}

	return node;
}


function Button(opts) {
	var self = this;
	opts = opts || {};
	
	this.html = "<input class='jN-button-object' type='image' src=''";
	this.css = '.jN-button-object { width: 80px; height: 12px; background-color: buttonface; color: buttontext; border:2px outset buttonface; padding:2px 8px; cursor:pointer; display:inline-block; zoom:1; *display: inline;}' +
		'.jN-button-object:hover{background-color: #E6F1FB; border-color: #0078d7;}' +
		'.jN-button-object:active {border-style: inset; padding: 3px 7px 1px 9px;}' ;
}

var ListView = function(parent, opts) {
	opts = opts || {};
	this.parent = parent;
	this.cols = opts.cols || (opts.headers ? opts.headers.length : 0);
	this.interactive = (opts.interactive !== false); // Enabled by default

	var doc = parent.document;
	this.table = doc.createElement("table");
	this.table.id = opts.id || "ListView";
	this.table.className = opts.className || opts["class"] || "";

	// Optional header row (kept at index 0 so .skip(1) works identically)
	if (opts.headers) {
		this.header = doc.createElement("tr");
		this.header.id = opts.headerId || "tableHeader";
		this.header.className = opts.headerClass || "row";

		var headHtml = [];
		for (var h = 0; h < opts.headers.length; h++) {
			var col = opts.headers[h];
			if (typeof col === "string") {
				headHtml.push("<td class='table-row-header cursor-pointer'>" + col + "</td>");
			} else {
				headHtml.push(
					"<td class='table-row-header cursor-pointer " + (col.className || "") + "' " +
					(col.title ? "title='" + col.title + "' " : "") +
					(col.name ? "name='" + col.name + "'" : "") + ">" +
					(col.text || "") + "</td>"
	 			);
			}
		}
		this.header.innerHTML = headHtml.join("");
		this.table.appendChild(this.header);

		// Built-in hover/active states for clickable header columns
		if (this.interactive) {
			var skipCount = (opts.skipHeaders !== undefined) ? opts.skipHeaders : 1;
			parent.byClass("table-row-header", this.header).skip(skipCount)
				.on("mouseover", function() {
					this.classList.add("any-hover");
					this.classList.add("color-black");
				})
				.on("mousedown", function() {
					this.classList.add("any-active");
				})
				.on("mouseup", function() {
					this.classList.remove("any-active");
				})
				.on("mouseout", function() {
					this.classList.remove("any-hover");
					this.classList.remove("any-active");
					this.classList.remove("color-black");
				});
		}
	}

	(opts.container || doc.body).appendChild(this.table);

	if (opts.css) {
		parent.appendCSS(opts.css, "style-" + this.table.id);
	}

	this.el = parent.enhance ? parent.enhance(this.table) : this.table;
};

ListView.prototype._bindItemStates = function(el) {
	el.onmouseover = function() {
		this.classList.add("any-hover");
	};
	el.onmousedown = function() {
		this.classList.add("any-active");
	};
	el.onmouseup = function() {
		this.classList.remove("any-active");
	};
	el.onmouseout = function() {
		this.classList.remove("any-hover");
		this.classList.remove("any-active");
	};
};

ListView.prototype.addItem = function(opts) {
	opts = opts || {};
	var item = this.parent.document.createElement("tr");
	if (opts.id) item.id = opts.id;
	item.className = opts.rowClass || "row";

	var cellsData = opts.cells || [];
	var html = [];
	for (var i = 0; i < this.cols; i++) {
		var cell = cellsData[i];
		if (cell && typeof cell === "object") {
			html.push(
				"<td" +
				(cell.id ? " id='" + cell.id + "'" : "") +
				(cell.className ? " class='" + cell.className + "'" : "") +
				(cell.name ? " name='" + cell.name + "'" : "") +
				(cell.title ? " title='" + cell.title + "'" : "") + ">" +
				(cell.text || "") + "</td>"
			);
		} else {
			html.push(
				"<td" +
				(opts.cellId ? " id='" + opts.cellId + "'" : "") +
				(opts.cellClass ? " class='" + opts.cellClass + "'" : "") +
				(opts.cellName ? " name='" + opts.cellName + "'" : "") +
				(opts.cellTitle ? " title='" + opts.cellTitle + "'" : "") + ">" +
				(cell !== undefined ? cell : (opts.cellText || "")) + "</td>"
			);
		}
	}

	item.innerHTML = html.join("");
	this.table.appendChild(item);

	var enhancedItem = this.parent.enhance ? this.parent.enhance(item) : item;
	if (this.interactive) {
		this._bindItemStates(enhancedItem);
	}

	return enhancedItem;
};
 
ListView.prototype.clear = function() {
	// Removes all data rows while keeping this.header intact at index 0
	var minChildren = this.header ? 1 : 0;
	while (this.table.children.length > minChildren) {
		this.table.removeChild(this.table.lastChild);
	}
};
 
ListView.prototype.items = function() {
	var enhanced = this.parent.enhance(this.table.children);
	return this.header ? enhanced.skip(1) : enhanced;
};

ListView.prototype.headers = function(skipCount) {
	if (!this.header) return [];
	var s = (skipCount !== undefined) ? skipCount : 1;
	return this.parent.byClass("table-row-header", this.header).skip(s);
};

ListView.prototype.updateHeaders = function(sortMode, ascending) {
	if (!this.header) return;
	var arrow = ascending ? " ▲" : " ▼";
	var cells = this.header.getElementsByTagName("td");

	for (var i = 0; i < cells.length; i++) {
		var cell = cells[i];
		var baseLabel = cell.getAttribute("title"); // "Description", "Line", "Tag"
		var colName = cell.getAttribute("name");    // "desc", "line", "tag"
		if (baseLabel) {
			cell.innerHTML = baseLabel + (colName === sortMode ? arrow : "");
		}
	}
};

function TemplateDockablePanel(opts) {
	var self = this;
	opts = opts || {};

	this.dock = Editor.createDockable({
		name: opts.name || "Custom Panel",
		docking: opts.docking || "right",
		onbeforeclose: function() {
			if (opts.onbeforeclose) {
				return opts.onbeforeclose.call(self);
			}
			self.dock.visible = false;
			return false;
		},
		onclose: function() {
			if (opts.onclose) opts.onclose.call(self);
		}
	});
	this.name = opts.name || "Custom Panel";
	var doc = this.dock.document;
	var win = doc.parentWindow;

	// Expose document & window directly on your template instance
	this.document = doc;
	this.window = win;

	
	

	// Optional: expose outer JS functions to HTML inline events as window.nppBridge
	if (opts.bridge) {
		win.nppBridge = opts.bridge;
	}

	doc.open();
	doc.write(
		'<!DOCTYPE html>' +
		'<html><head>' +
		'<meta http-equiv="X-UA-Compatible" content="IE=edge">' +
		'<style>' + (opts.css || '') + '</style>' +
		'</head><body>' +
		(opts.html || '') +
		'<script>' +
		'window._jnEval = function(c) { try { return eval("(" + c + ")"); } catch(e) { return eval(c); } };' +
		// Disable IE right-click menu, F5/Ctrl+R refresh, Backspace back, drag, and accidental selection
		'document.oncontextmenu = function() { return false; };' +
		'document.onkeydown = function(e) {' +
			'e = e || window.event;' +
			'var k = e.keyCode || e.which;' +
			'var t = (e.target || e.srcElement).tagName.toUpperCase();' +
			'var isInput = (t === "INPUT" || t === "TEXTAREA" || t === "SELECT");' +
			'if (k === 116 || (e.ctrlKey && k === 82)) { e.keyCode = 0; e.returnValue = false; return false; }' +
			'if (k === 8 && !isInput) { e.returnValue = false; return false; }' +
		'};' +
		'document.onselectstart = function(e) {' +
			'e = e || window.event;' +
			'var t = (e.target || e.srcElement).tagName.toUpperCase();' +
			'return (t === "INPUT" || t === "TEXTAREA");' +
		'};' +
		'document.ondragstart = function() { return false; };' +
		(opts.script || '') +
		'<\/script>' +
		'</body></html>'
	);
	doc.close();
	
	this.appendCSS = function(CSS, id) {
		if (!CSS) return;
		// Prevent duplicate widget styles if an id is provided
		if (id && doc.getElementById(id)) return;

		var style = doc.createElement("style");
		style.type = "text/css";
		if (id) style.id = id;

		if (style.styleSheet) {
			style.styleSheet.cssText = CSS;
		} else {
			style.appendChild(doc.createTextNode(CSS));
		}
		doc.head.appendChild(style);
	};

	// Built-in DOM helpers scoped automatically to this panel's document
	this.byId = function(id) {
		return self.enhance(doc.getElementById(id));
	};

	this.byClass = function(cls, root) {
		root = root || doc;
		var matched = [], all = root.getElementsByTagName("*");
		for (var i = 0; i < all.length; i++) {
			if ((" " + all[i].className + " ").indexOf(" " + cls + " ") !== -1) {
				matched.push(all[i]);
			}
		}
		return self.enhance(matched);
	};

	this.enhance = function(target, listIdx) {
		if (!target) return target;
		if (!target.nodeType && target.length !== undefined) {
			var list = [];
			for (var i = 0; i < target.length; i++) {
				if (target[i] && target[i].nodeType === 1) {
					list.push(self.enhance(target[i], list.length));
				}
			}
			list.on = function(eventName, handler) {
				for (var j = 0; j < this.length; j++) {
					this[j]["on" + eventName] = handler;
				}
				return this;
			};
			list.skip = function(count) {
				return self.enhance(this.slice(count || 1));
			};
			return list;
		}

		var el = target;
		

		function getClasses() {
			var trimmed = (el.className || "").replace(/^\s+|\s+$/g, "");
			return trimmed ? trimmed.split(/\s+/) : [];
		}
		function indexOf(arr, item) {
			for (var i = 0; i < arr.length; i++) {
				if (arr[i] === item) return i;
			}
			return -1;
		}
		el.index = function() {
			var idx = 0, curr = el;
			while ((curr = curr.previousSibling) !== null) {
				if (curr.nodeType === 1) idx++;
			}
			return idx;
		};
		if (el.classList) return el;
		el.classList = {
			contains: function(cls) { return indexOf(getClasses(), cls) !== -1; },
			add: function(cls) {
				var c = getClasses();
				if (indexOf(c, cls) === -1) { c.push(cls); el.className = c.join(" "); }
			},
			remove: function(cls) {
				var c = getClasses(), idx = indexOf(c, cls);
				if (idx !== -1) { c.splice(idx, 1); el.className = c.join(" "); }
			},
			toggle: function(cls) {
				if (this.contains(cls)) { this.remove(cls); return false; }
				this.add(cls); return true;
			},
			tostr: function() {
				return String(getClasses());
			}
		};

		

		return el;
	};
	this.resolve = function(target, root) {
		if (!target) return target;

		// String selector: "#myId" -> byId, ".myClass" -> byClass
		if (typeof target === "string") {
			var s = target.replace(/^\s+|\s+$/g, "");
			if (s.charAt(0) === "#") return self.byId(s.slice(1));
			if (s.charAt(0) === ".") return self.byClass(s.slice(1), root);
			return self.byId(s) || self.byClass(s, root);
		}

		// Already-enhanced element or list
		if (target._enhanced) return target;

		// Single DOM element, NodeList, HTMLCollection, or Array
		return self.enhance(target);
	};


}


TemplateDockablePanel.prototype.show = function() {
	this.dock.visible = true;
};

TemplateDockablePanel.prototype.hide = function() {
	this.dock.visible = false;
};

TemplateDockablePanel.prototype.toggleVisibility = function() {
	if (!this.dock.visible) { this.dock.visible = true; }
	else { this.dock.visible = false; }
};

(function() {
	// 1. Custom Snippets (Add or modify your snippets here)
	var mySnippets = [
		{ name: "Árvíztűrő tükörfúrógép", code: "Árvíztűrő tükörfúrógép" },
		{ name: "Čevapčići Greeting", code: "Pozdrav! Kako ste?" },
		{ name: "HTML5 Boilerplate", code: "<!DOCTYPE html>\n<html>\n<head><title></title></head>\n<body>\n\n</body>\n</html>" },
		{ name: "Console Log", code: "console.log();" }
	];

	// 2. Notepad++ Menu Commands
	var menuCommands = [
		{ name: "File: New", id: 41001 },
		{ name: "File: Open...", id: 41002 },
		{ name: "File: Save", id: 41006 },
		{ name: "Edit: Uppercase", id: 42016 },
		{ name: "Edit: Lowercase", id: 42017 },
		{ name: "Edit: Trim Trailing Space", id: 42024 },
		{ name: "View: Word Wrap", id: 44022 },
		{ name: "View: Show All Characters", id: 44020 },
		{ name: "Encoding: Convert to UTF-8", id: 45008 }
	];

	// Automatically include all built-in MenuCmds if available in jN
	if (typeof MenuCmds !== "undefined") {
		for (var key in MenuCmds) {
			if (typeof MenuCmds[key] === "number") {
				menuCommands.push({
					name: key.replace(/_/g, " "),
					id: MenuCmds[key]
				});
			}
		}
	}

	// 3. Diacritic-Insensitive Normalization Map (JScript-safe)
	var accentMap = {
		'à':'a','á':'a','â':'a','ã':'a','ä':'a','å':'a','ă':'a','ą':'a','ā':'a',
		'ç':'c','ć':'c','č':'c','ĉ':'c','ċ':'c',
		'ď':'d','đ':'d',
		'è':'e','é':'e','ê':'e','ë':'e','ě':'e','ę':'e','ē':'e','ė':'e',
		'ğ':'g','ġ':'g','ģ':'g',
		'ĥ':'h','ħ':'h',
		'ì':'i','í':'i','î':'i','ï':'i','ĩ':'i','ī':'i','į':'i','ı':'i',
		'ĵ':'j',
		'ķ':'k',
		'ĺ':'l','ļ':'l','ľ':'l','ł':'l',
		'ñ':'n','ń':'n','ņ':'n','ň':'n',
		'ò':'o','ó':'o','ô':'o','õ':'o','ö':'o','ø':'o','ő':'o','ō':'o',
		'ŕ':'r','ŗ':'r','ř':'r',
		'ś':'s','ŝ':'s','ş':'s','š':'s','ș':'s',
		'ţ':'t','ť':'t','ŧ':'t','ț':'t',
		'ù':'u','ú':'u','û':'u','ü':'u','ũ':'u','ū':'u','ů':'u','ű':'u','ų':'u',
		'ŵ':'w',
		'ý':'y','ÿ':'y','ŷ':'y',
		'ź':'z','ż':'z','ž':'z'
	};

	function removeAccents(str) {
		return String(str).toLowerCase().replace(/[^\u0000-\u007E]/g, function(ch) {
			return accentMap[ch] || ch;
		});
	}

	function escapeHtml(str) {
		return String(str)
			.replace(/&/g, "&amp;")
			.replace(/</g, "&lt;")
			.replace(/>/g, "&gt;");
	}

	// Checks if any word in target text starts with cleanQuery (accent-insensitive)
	function matchesPrefix(cleanText, cleanQuery) {
		var words = cleanText.split(/[\s\.,;:!?()\[\]{}"'\/\\_-]+/);
		for (var i = 0; i < words.length; i++) {
			if (words[i].indexOf(cleanQuery) === 0) return true;
		}
		return false;
	}

	// 4. Panel State
	var panel = null;
	var dock = null;
	var listContainer = null;
	var emptyMsg = null;
	var allResults = [];
	var sortMode = "type";
	var ascending = true;
	var scopeFilter = "all"; // "all" | "doc" | "snip" | "menu"

	function jumpToLine(lineIndex) {
		var view = Editor.currentView;
		if (!view || lineIndex >= view.lines.count) return;

		var maxLine = view.lines.count - 1;
		var screenOffset = 35;

		view.line = 0;
		view.line = Math.min(maxLine, lineIndex + screenOffset);
		view.line = lineIndex;
		if (view.grabFocus) view.grabFocus();
	}

	function sortObjectsByKey(arr, key, asc) {
		if (!arr || arr.length <= 1 || !key) return arr;
		var dir = (asc === false) ? -1 : 1;

		arr.sort(function(a, b) {
			var va = a ? a[key] : null;
			var vb = b ? b[key] : null;
			if (va === vb) return 0;
			if (va === null || va === undefined) return -1 * dir;
			if (vb === null || vb === undefined) return 1 * dir;

			var na = Number(va), nb = Number(vb);
			if (!isNaN(na) && !isNaN(nb) && String(va) !== "" && String(vb) !== "") {
				return (na < nb ? -1 : 1) * dir;
			}
			var sa = String(va).toLowerCase(), sb = String(vb).toLowerCase();
			return (sa < sb ? -1 : (sa > sb ? 1 : 0)) * dir;
		});
		return arr;
	}

	// 5. Render Results into your ListView
	function renderResults(items) {
		if (!listContainer || !dock) return;
		listContainer.clear();

		if (!items || items.length === 0) {
			listContainer.table.style.display = "none";
			emptyMsg.style.display = "block";
			return;
		}

		emptyMsg.style.display = "none";
		listContainer.table.style.display = "";
		listContainer.updateHeaders(sortMode, ascending);

		for (var i = 0; i < items.length; i++) {
			var item = items[i];
			var badgeClass = "tag-" + item.kind;

			var row = listContainer.addItem({
				rowClass: "row result-item",
				cells: [
					{ text: "[" + item.type + "]", className: "tag " + badgeClass },
					{ text: escapeHtml(item.desc), className: "desc", title: item.desc },
					{ text: item.info, className: "info-col" }
				]
			});

			row._itemData = item;
			row.onclick = function() {
				var data = this._itemData;
				if (data.kind === "doc") {
					jumpToLine(data.line);
				} else if (data.kind === "snip") {
					var view = Editor.currentView;
					if (view) {
						view.selection = data.code;
						if (view.grabFocus) view.grabFocus();
					}
				} else if (data.kind === "menu") {
					Editor.runMenuCmd(data.cmdId);
				}
			};
		}
	}

	// 6. Execute Diacritic-Insensitive Search across Document, Snippets, & Menus
	function performSearch() {
		if (!panel || !listContainer) return;

		var rawQuery = panel.byId("searchInput").value.replace(/^\s+|\s+$/g, "");
		if (!rawQuery) {
			allResults = [];
			emptyMsg.innerHTML = "Type to search document, snippets, and menus...";
			renderResults([]);
			return;
		}

		var cleanQuery = removeAccents(rawQuery);
		var matches = [];

		// A. Search Active Document Lines
		if (scopeFilter === "all" || scopeFilter === "doc") {
			var view = Editor.currentView;
			if (view && view.lines) {
				var count = view.lines.count;
				for (var i = 0; i < count; i++) {
					var lineText = view.lines.get(i).text.replace(/[\r\n]+$/g, "");
					if (!lineText) continue;

					var cleanLine = removeAccents(lineText);
					if (matchesPrefix(cleanLine, cleanQuery)) {
						matches.push({
							kind: "doc",
							type: "DOC",
							desc: lineText.replace(/^\s+/, ""),
							info: "L" + (i + 1),
							sortVal: i + 1,
							line: i
						});
					}
				}
			}
		}

		// B. Search Snippets
		if (scopeFilter === "all" || scopeFilter === "snip") {
			for (var s = 0; s < mySnippets.length; s++) {
				var snip = mySnippets[s];
				if (matchesPrefix(removeAccents(snip.name), cleanQuery)) {
					matches.push({
						kind: "snip",
						type: "SNIP",
						desc: snip.name,
						info: "Insert",
						sortVal: 0,
						code: snip.code
					});
				}
			}
		}

		// C. Search Menu Commands
		if (scopeFilter === "all" || scopeFilter === "menu") {
			for (var m = 0; m < menuCommands.length; m++) {
				var cmd = menuCommands[m];
				if (matchesPrefix(removeAccents(cmd.name), cleanQuery)) {
					matches.push({
						kind: "menu",
						type: "MENU",
						desc: cmd.name,
						info: "Run",
						sortVal: cmd.id,
						cmdId: cmd.id
					});
				}
			}
		}

		allResults = matches;
		if (allResults.length === 0) {
			emptyMsg.innerHTML = "No matches found for '" + escapeHtml(rawQuery) + "'.";
		}

		sortObjectsByKey(allResults, sortMode, ascending);
		renderResults(allResults);
	}

	// 7. Build Dockable Panel UI using TemplateDockablePanel, createEl, & ListView
	function showAccentSearchSidebar() {
		if (panel) {
			panel.show();
			var inp = panel.byId("searchInput");
			if (inp) inp.focus();
			performSearch();
			return;
		}

		panel = new TemplateDockablePanel({
			name: "Accent Search",
			docking: "right",
			css:
				"body { font-family: 'Segoe UI', Tahoma, sans-serif; font-size: 12px; margin: 0; padding: 6px; background: #f5f5f5; }" +
				".toolbar { margin-bottom: 6px; }" +
				".scope-bar { margin-top: 4px; }" +
				".scope-btn { font-size: 11px; padding: 1px 6px; margin-right: 3px; border: 1px solid #bbb; background: #e9e9e9; cursor: pointer; display: inline-block; }" +
				".scope-btn.active-scope { background: #00457D; color: #ffffff; border-color: #00457D; font-weight: bold; }" +
				"#ListView { width: 100%; border-collapse: collapse; table-layout: fixed; }" +
				".result-item { background-color: #ffffff; border-bottom: 1px solid #ddd; cursor: pointer; }" +
				".result-item td { padding: 3px 4px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }" +
				".empty { color: #777; font-style: italic; padding: 8px 4px; }" +
				".cursor-pointer { cursor: pointer; }" +
				"#tableHeader { background-color: #00457D; }" +
				".table-row-header { cursor: pointer; color: #ffffff; padding: 3px 4px; font-weight: bold; }" +
				".color-black { color: #000000; }" +
				".type-header { width: 46px; }" +
				".desc-header { width: auto; }" +
				".info-header { width: 48px; text-align: right; }" +
				".tag { width: 46px; font-size: 9px; font-weight: bold; }" +
				".tag-doc { color: #0066cc; }" +
				".tag-snip { color: #107c10; }" +
				".tag-menu { color: #881798; }" +
				".desc { color: #333; }" +
				".info-col { width: 48px; color: #666; font-size: 11px; text-align: right; }" +
				"#searchInput { width: 100%; height: 24px; padding: 2px 4px; box-sizing: border-box; border: 1px solid #999; }" +
				".small-button { width: 20px; height: 20px; margin-left: 4px; background-position: center center; background-repeat: no-repeat; background-color: buttonface; border: 1px outset buttonface; cursor: pointer; }" +
				".small-button:hover { background-color: #DBF1FD; border-color: #0078d7; }" +
				".small-button:active { border-style: inset; }" +
				"#clearButton { background-image: url('data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAwAAAAMCAYAAABWdVznAAAACXBIWXMAAA7EAAAOxAGVKw4bAAAAbUlEQVQoU2NkgIL/DAwM/xkYGBgYGRkZ/zMwMPxnYGBgYGRkZGRgYGBgZGRk/M/AwPCfgYGBgZGRkZGBgYGBkZGR8T8DA8N/BgYGBkZGRkYGBgYGRkZGxv8MDAz/GRgYGBgZGRkZGBgYGRkZGf8DAK1gEQn8+9fKAAAAAElFTkSuQmCC'); }" +
				".any-hover { background-color: #DBF1FD; }" +
				".any-active { background-color: #AEE0FB; }"
		});

		dock = panel.dock;
		var doc = panel.document;

		// Build Toolbar using your createEl helper
		var searchInput = createEl(doc, "input", {
				id: "searchInput",
				type: "text",
				placeholder: "Search (e.g. 'a' -> â, ă, ą, á)...",
				onkeyup: function() {
					performSearch();
				}
		});
		var clearBtn = createEl(doc, "input", {
			id: "clearButton",
			className: "small-button cursor-pointer",
			type: "button",
			value: "X",
			title: "Clear Search",
			onclick: function() {
				searchInput.value = "";
				searchInput.focus();
				performSearch();
			}
		});
		// Scope filter tabs (All | Doc | Snippets | Menus)
		var scopes = [
			{ id: "all", label: "All" },
			{ id: "doc", label: "Document" },
			{ id: "snip", label: "Snippets" },
			{ id: "menu", label: "Menus" }
		];
		var scopeButtons = [];
		for (var s = 0; s < scopes.length; s++) {
			(function(sc) {
				var btn = createEl(doc, "span", {
					className: "scope-btn" + (sc.id === "all" ? " active-scope" : ""),
					onclick: function() {
						scopeFilter = sc.id;
						for (var b = 0; b < scopeButtons.length; b++) {
							scopeButtons[b].className = "scope-btn";
						}
						this.className = "scope-btn active-scope";
						performSearch();
					}
				}, [sc.label]);
				scopeButtons.push(btn);
			})(scopes[s]);
		}
		var toolbar = createEl(doc, "div", { id: "tbar", className: "toolbar" }, [
			createEl(doc, "table", { style: "width:100%; border-collapse:collapse;" }, [
					createEl(doc, "tr", null, [
							createEl(doc, "td", null, [searchInput]),
							createEl(doc, "td", { style: "width:26px;" }, [clearBtn])
					])
			]),
			createEl(doc, "div", { className: "scope-bar" }, scopeButtons)
		]);
		doc.body.appendChild(toolbar);
		emptyMsg = createEl(doc, "div", { className: "empty" }, [
				"Type to search document, snippets, and menus..."
		]);
		doc.body.appendChild(emptyMsg);
		// Instantiate your ListView component
		listContainer = new ListView(panel, {
			id: "ListView",
			skipHeaders: 0, // Make all 3 headers sortable
			headers: [
				{ text: "Type", className: "type-header", title: "Type", name: "type" },
				{ text: "Match", className: "desc-header", title: "Match", name: "desc" },
				{ text: "Info", className: "info-header", title: "Info", name: "sortVal" }
			]
		});
		listContainer.table.style.display = "none";
		// Enable column sorting on header click
		listContainer.headers(0).on("click", function() {
			var clickedMode = this.getAttribute("name");
			if (!clickedMode) return;
			if (sortMode === clickedMode) {
				ascending = !ascending;
			} else {
				sortMode = clickedMode;
				ascending = true;
			}
			sortObjectsByKey(allResults, sortMode, ascending);
			renderResults(allResults);
		});
		searchInput.focus();
	}
	// 8. Register Menu Item & Editor Listeners
	var menu = Editor.addMenu("Accent Search");
	menu.addItem({
		text: "Toggle Accent Search Panel",
		ctrl: true,
		shift: true,
		cmd: function() {
			if (!panel) {
				showAccentSearchSidebar();
			} else {
				panel.toggleVisibility();
				if (panel.dock.visible) {
					panel.byId("searchInput").focus();
					performSearch();
				}
			}
		}
	});
	Editor.setListener({
		BUFFERACTIVATED: function() {
			if (dock && dock.visible) performSearch();
		},
		FILESAVED: function() {
			if (dock && dock.visible) performSearch();
		}
	});
})();
