extends CanvasLayer
## Generic touch input overlay injected by pc2android for Godot 3 and Godot 4.
##
## It draws semi-transparent virtual buttons and maps touches or mouse clicks on
## them to built-in ui_* actions through Input.action_press/action_release plus
## synthesized InputEventAction events. Signal syntax and object properties are
## chosen so the same script parses and runs on Godot 3.x and Godot 4.x.

const OVERLAY_LAYER = 64
const BUTTON_ALPHA = 0.30
const ACTION_CONFIRM = "ui_accept"
const ACTION_CANCEL = "ui_cancel"
const ACTION_LEFT = "ui_left"
const ACTION_RIGHT = "ui_right"
const ACTION_UP = "ui_up"
const ACTION_DOWN = "ui_down"

var _godot_major = 4
var _touch_actions = {}
var _visuals = []
var _layout_size = Vector2.ZERO

func _ready() -> void:
	layer = OVERLAY_LAYER
	var info = Engine.get_version_info()
	_godot_major = int(info.get("major", 4))
	_build_visuals()
	_layout()

func _button_defs() -> Array:
	var view_size = get_viewport().get_visible_rect().size
	var w = view_size.x
	var h = view_size.y
	var side = w if w < h else h
	var unit = side * 0.16
	var margin = side * 0.04
	var gap = unit * 0.12
	var arrow_x = margin
	var arrow_y = h - margin - unit * 3.0 - gap * 2.0
	var right_x = w - margin - unit * 2.0 - gap
	var right_y = h - margin - unit
	return [
		{"action": ACTION_UP, "x": arrow_x + unit + gap, "y": arrow_y, "w": unit, "h": unit},
		{"action": ACTION_LEFT, "x": arrow_x, "y": arrow_y + unit + gap, "w": unit, "h": unit},
		{"action": ACTION_RIGHT, "x": arrow_x + (unit + gap) * 2.0, "y": arrow_y + unit + gap, "w": unit, "h": unit},
		{"action": ACTION_DOWN, "x": arrow_x + unit + gap, "y": arrow_y + (unit + gap) * 2.0, "w": unit, "h": unit},
		{"action": ACTION_CONFIRM, "x": right_x, "y": right_y, "w": unit, "h": unit},
		{"action": ACTION_CANCEL, "x": right_x + unit + gap, "y": right_y - unit - gap, "w": unit, "h": unit},
	]

func _button_color(action) -> Color:
	if action == ACTION_CONFIRM:
		return Color(0.30, 0.85, 0.40, BUTTON_ALPHA)
	if action == ACTION_CANCEL:
		return Color(0.95, 0.40, 0.40, BUTTON_ALPHA)
	return Color(1.0, 1.0, 1.0, BUTTON_ALPHA)

func _build_visuals() -> void:
	for entry in _button_defs():
		var rect = ColorRect.new()
		rect.color = _button_color(entry["action"])
		rect.set("mouse_filter", 2)
		add_child(rect)
		_visuals.append({"action": entry["action"], "node": rect})

func _place(node, x, y, w, h) -> void:
	if _godot_major >= 4:
		node.set("position", Vector2(x, y))
		node.set("size", Vector2(w, h))
	else:
		node.set("rect_position", Vector2(x, y))
		node.set("rect_size", Vector2(w, h))

func _layout() -> void:
	_layout_size = get_viewport().get_visible_rect().size
	var defs = _button_defs()
	for index in range(defs.size()):
		var entry = defs[index]
		if index >= _visuals.size():
			break
		var node = _visuals[index]["node"]
		_place(node, entry["x"], entry["y"], entry["w"], entry["h"])

func _action_at(position) -> String:
	for entry in _button_defs():
		var x0 = entry["x"]
		var y0 = entry["y"]
		var x1 = x0 + entry["w"]
		var y1 = y0 + entry["h"]
		if position.x >= x0 and position.x <= x1:
			if position.y >= y0 and position.y <= y1:
				return entry["action"]
	return ""

func _emit_action(action, pressed) -> void:
	if pressed:
		Input.action_press(action)
	else:
		Input.action_release(action)
	if not InputMap.has_action(action):
		return
	var event = InputEventAction.new()
	event.action = action
	event.pressed = pressed
	Input.parse_input_event(event)

func _press_pointer(pointer_id, position) -> void:
	if _touch_actions.has(pointer_id):
		_release_pointer(pointer_id)
	var action = _action_at(position)
	if action == "":
		return
	_touch_actions[pointer_id] = action
	_emit_action(action, true)

func _release_pointer(pointer_id) -> void:
	if not _touch_actions.has(pointer_id):
		return
	var action = _touch_actions[pointer_id]
	_touch_actions.erase(pointer_id)
	for other in _touch_actions.values():
		if other == action:
			return
	_emit_action(action, false)

func _handle_pointer(pointer_id, position, pressed) -> void:
	if pressed:
		_press_pointer(pointer_id, position)
	else:
		_release_pointer(pointer_id)

func _input(event) -> void:
	var view_size = get_viewport().get_visible_rect().size
	if view_size != _layout_size:
		_layout()
	if event is InputEventScreenTouch:
		_handle_pointer(event.index, event.position, event.pressed)
	elif event is InputEventMouseButton:
		if event.button_index == 1:
			_handle_pointer(-1, event.position, event.pressed)
