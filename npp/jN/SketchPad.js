(function(){
	var SketchTool = {
		panel: null,
		pad: null,

		toggle: function() {
			if (this.panel && !this.panel._destroyed) {
				this.panel.toggle();
				return;
			}
			var self = this;
			this.panel = new NPPUI.DockPanel({
				dockable: {
					name: "Quick Sketch Pad",
					docking: "floating"
				}
			});
			this.pad = new NPPUI.SketchPad(this.panel, {
				width: 560,
				height: 380,
				onCopyExit: function() {
					self.panel.hide();
				}
			});
		}
	};

	var toolsMenu = UserJN.getMenu("User Tools");
	toolsMenu.addItem({
		text: "Toggle Quick Sketch Pad\tCtrl+Shift+D",
		cmd: function() { SketchTool.toggle(); }
	});
})();