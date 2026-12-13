# -*- coding: utf-8 -*-
import re
from Npp import notepad, editor

_LAST_PAIR = u'u","'

def toggle_anything():
	global _LAST_PAIR
	val = notepad.prompt(
		u"Enter start,end characters to toggle around selected lines (e.g. u\",\" or <li>,</li>):",
		u"Toggle Anything",
		_LAST_PAIR
	)
	if not val or u"," not in val:
		return

	_LAST_PAIR = val
	prefix, suffix = val.split(u",", 1)

	sel_start = editor.getSelectionStart()
	sel_end = editor.getSelectionEnd()
	start_line = editor.lineFromPosition(sel_start)
	end_line = editor.lineFromPosition(sel_end)
	if sel_end > sel_start and editor.positionFromLine(end_line) == sel_end:
		end_line -= 1

	lines = [editor.getLine(i).rstrip("\r\n") for i in range(start_line, end_line + 1)]
	non_empty = [ln for ln in lines if ln.strip()]
	if not non_empty:
		return

	p_esc = re.escape(prefix)
	s_esc = re.escape(suffix)
	wrapped_re = re.compile(u"^(\\s*)" + p_esc + u"(.*)" + s_esc + u"(\\s*)$")

	all_wrapped = all(wrapped_re.match(ln) for ln in non_empty)

	new_lines = []
	for ln in lines:
		if not ln.strip():
			new_lines.append(ln)
		elif all_wrapped:
			new_lines.append(wrapped_re.sub(lambda m: m.group(1) + m.group(2) + m.group(3), ln))
		else:
			new_lines.append(re.sub(
				u"^(\\s*)(.+?)(\\s*)$",
				lambda m: m.group(1) + prefix + m.group(2) + suffix + m.group(3),
				ln
			))

	eol = ["\r\n", "\r", "\n"][editor.getEOLMode()]
	replace_start = editor.positionFromLine(start_line)
	replace_end = editor.getLineEndPosition(end_line)

	editor.beginUndoAction()
	editor.setTargetRange(replace_start, replace_end)
	editor.replaceTarget(eol.join(new_lines))
	editor.endUndoAction()

toggle_anything()
