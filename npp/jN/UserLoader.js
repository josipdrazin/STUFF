(function() {
	if (!Array.prototype.filter) {
		Array.prototype.filter = function(predicate, ctx) {
			var out = [];
			for (var i = 0; i < this.length; i++) {
				if (predicate.call(ctx, this[i], i, this)) {
					out.push(this[i]);
				}
			}
			return out;
		};
	}

	if (!Array.prototype.grep) {
		Array.prototype.grep = function(pattern, invert) {
			var isRegex = (pattern && typeof pattern.test === "function");
			var isFn = (typeof pattern === "function" && !isRegex);

			if (!isRegex && !isFn) {
				var str = String(pattern);
				if (str.indexOf("*") !== -1 || str.indexOf("?") !== -1) {
					var escaped = str.replace(/([.+^=!:${}()|\[\]\/\\])/g, "\\$1")
							 .replace(/\*/g, ".*")
							 .replace(/\?/g, ".");
					pattern = new RegExp(escaped, "i");
					isRegex = true;
				}
			}

			var query = (!isRegex && !isFn) ? String(pattern).toLowerCase() : "";

			return this.filter(function(item) {
				var matched = false;
				if (isFn) {
					matched = !!pattern(item);
				} else if (isRegex) {
					pattern.lastIndex = 0;
					matched = pattern.test(String(item));
				} else {
					matched = (String(item).toLowerCase().indexOf(query) !== -1);
				}
				return invert ? !matched : matched;
			});
		};
	}

	var _fso = (typeof fso !== "undefined" && fso) ? fso : new ActiveXObject("Scripting.FileSystemObject");

	if (typeof Editor === "undefined" || !Editor.pluginConfigDir) return;

	var userBaseDir = _fso.BuildPath(Editor.pluginConfigDir, "jN");
	var userIncludesDir = _fso.BuildPath(userBaseDir, "includes");
	var userIconsDir = _fso.BuildPath(userBaseDir, "icons");

	// Ensure <pluginConfigDir>\jN\includes and \icons exist
	if (!_fso.FolderExists(userBaseDir)) _fso.CreateFolder(userBaseDir);
	if (!_fso.FolderExists(userIncludesDir)) _fso.CreateFolder(userIncludesDir);
	if (!_fso.FolderExists(userIconsDir)) _fso.CreateFolder(userIconsDir);

	var _menus = {};

	// Expose clean paths, menu helper, and loader globally for your scripts
	UserJN = {
		baseDir: userBaseDir,
		includesDir: userIncludesDir,
		iconsDir: userIconsDir,
		require: function(relPath) {
			var fullPath = _fso.GetAbsolutePathName(_fso.BuildPath(userIncludesDir, relPath));
			if (_fso.FileExists(fullPath)) {
				require(fullPath);
			}
		},
		getMenu: function(menuName) {
			if (_menus[menuName]) return _menus[menuName];
			var m = Editor.addMenu(menuName);
			_menus[menuName] = m;
			return m;
		},
		getPath: function(subFolder, fileName) {
			var dir = subFolder ? _fso.BuildPath(userBaseDir, subFolder) : userBaseDir;
			if (!_fso.FolderExists(dir)) _fso.CreateFolder(dir);
			return fileName ? _fso.BuildPath(dir, fileName) : dir;
		}
	};

	// 1. Load NPPUI.js FIRST so NPPUI is available to all user scripts
	UserJN.require("NPPUI.js");

	// 2. Expose global OutGridView(data, cfg) helper
	function normalizeGridData(data) {
		if (data === null || data === undefined) {
			return [{ Value: String(data) }];
		}

		if (data instanceof Array || (typeof data.length === "number" && typeof data !== "string" && typeof data !== "function")) {
			if (data.length === 0) return [{ Info: "(Empty array)" }];
			var first = data[0];
			if (first && typeof first === "object" && !(first instanceof Array)) {
				return data;
			}
			var primRows = [];
			for (var i = 0; i < data.length; i++) {
				primRows.push({ Index: i, Value: data[i] });
			}
			return primRows;
		}

		if (typeof data === "object") {
			var kvRows = [];
			for (var k in data) {
				try {
					var val = data[k];
					var typeStr = typeof val;
					if (typeStr === "function") val = "[Function]";
					kvRows.push({ Property: k, Type: typeStr, Value: val });
				} catch (e) {
					kvRows.push({ Property: k, Type: "COM/Restricted", Value: "<unreadable>" });
				}
			}
			return kvRows.length ? kvRows : [{ Value: String(data) }];
		}

		return [{ Type: typeof data, Value: data }];
	}

	OutGridView = function(data, cfg) {
		cfg = cfg || {};
		var rows = normalizeGridData(data);

		var panel = new NPPUI.DockPanel({
			dockable: {
				name: cfg.title || "Out-GridView",
				docking: cfg.docking || "bottom"
			}
		});
		panel.clear();
		panel.show();

		return new NPPUI.GridView(panel, {
			height: cfg.height || "240px",
			rows: rows,
			columns: cfg.columns || null,
			multiSelect: cfg.multiSelect,
			onSelect: cfg.onSelect,
			onSubmit: cfg.onSubmit
		});
	};

	// 3. Auto-load all remaining .js files in <pluginConfigDir>\jN\includes\
	var folder = _fso.GetFolder(userIncludesDir);
	var files = new Enumerator(folder.Files);
	for (; !files.atEnd(); files.moveNext()) {
		var file = files.item();
		var name = file.Name;
		if (/\.js$/i.test(name) && !/^NPPUI\.js$/i.test(name)) {
			require(file.Path);
		}
	}
	
	function getKeys(x) {
		var arr = [];
		for (var i in x) {
			arr.push(i);
		}
		return arr;
	}
	
	function getValues(x) {
		var arr = [];
		for (var i in x) {
			arr.push(x[i]);
		}
		return arr;
	}
	Object.prototype.keys = function() {
		var result = [];
		for (var k in this) {
			if (this.hasOwnProperty(k)) {
				result.push(k);
			}
		}
		return result;
	};
	Object.prototype.values = function() {
		var result = [];
		for (var k in this) {
			if (this.hasOwnProperty(this[k])) {
				result.push(this[k]);
			}
		}
		return result;
	};
})();
