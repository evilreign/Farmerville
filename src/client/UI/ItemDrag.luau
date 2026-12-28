--!strict
-- Picking things up on the screen and dragging them, with the mouse or a finger.
--   ItemDrag.source(object, ref, list?)   this can be dragged; list: the scrolling list it is in
--   ItemDrag.start(handlers)
--   ItemDrag.wasDrag() -> boolean         ask it in a button's click: true when that click was
--                                         the end of a drag, and so isn't one
--
-- A mouse picks up as soon as it moves with the button down. In a list, a finger that moves
-- scrolls, so there it has to rest on the thing for a moment first. Whoever lets go without
-- having moved has just clicked.
--
-- It looks at where things are instead of listening to them, because the buttons on a card
-- keep the presses to themselves.
local UserInputService = game:GetService("UserInputService")

local ItemDrag = {}

local MOUSE_MOVE = 7 -- pixels before a press is a drag
local FINGER_MOVE = 12
local REST = 0.28 -- seconds a finger rests on a card to pick it up
local CLICK_AFTER = 0.15 -- a click comes at most this long after letting go

export type Handlers = {
	may: () -> boolean,
	picked: (ref: string, at: Vector2, touch: boolean, fromList: boolean) -> (),
	moved: (at: Vector2) -> (),
	dropped: (at: Vector2?) -> (), -- nil: it was called off
}

type Source = { ref: string, list: ScrollingFrame? }
type Press = { input: InputObject, touch: boolean, source: Source, start: Vector2, at: Vector2, moved: boolean, dragging: boolean }

local sources: { [GuiObject]: Source } = {}
local handlers: Handlers? = nil
local press: Press? = nil
local endedAt = -math.huge

function ItemDrag.source(object: GuiObject, ref: string, list: ScrollingFrame?)
	if not sources[object] then
		object.Destroying:Connect(function()
			sources[object] = nil
		end)
	end
	sources[object] = { ref = ref, list = list }
end

-- For a slot that is empty now.
function ItemDrag.noSource(object: GuiObject)
	sources[object] = nil
end

function ItemDrag.wasDrag(): boolean
	local p = press
	return (p ~= nil and p.dragging and p.moved) or os.clock() - endedAt < CLICK_AFTER
end

local function inside(object: GuiObject, at: Vector2): boolean
	local from, size = object.AbsolutePosition, object.AbsoluteSize
	return at.X >= from.X and at.Y >= from.Y and at.X <= from.X + size.X and at.Y <= from.Y + size.Y
end

local function onScreen(object: GuiObject): boolean
	local node: Instance? = object
	while node do
		if node:IsA("GuiObject") then
			if not node.Visible then
				return false
			end
		elseif node:IsA("LayerCollector") then
			return node.Enabled
		end
		node = node.Parent
	end
	return false
end

-- What isn't in a list is a slot of the bar, which is in front of the cards.
local function sourceAt(at: Vector2): Source?
	local found: Source? = nil
	for object, source in sources do
		if inside(object, at) and (not source.list or inside(source.list, at)) and onScreen(object) then
			if not source.list then
				return source
			end
			found = source
		end
	end
	return found
end

local function pick(p: Press)
	p.dragging = true
	if p.touch and p.source.list then
		p.source.list.ScrollingEnabled = false
	end
	local h = handlers :: Handlers
	h.picked(p.source.ref, p.at, p.touch, p.source.list ~= nil)
end

local function finish(at: Vector2?)
	local p = press
	press = nil
	if not p or not p.dragging then
		return
	end
	if p.touch and p.source.list then
		p.source.list.ScrollingEnabled = true
	end
	if p.moved then
		endedAt = os.clock()
	end
	(handlers :: Handlers).dropped(if p.moved then at else nil)
end

local function pointOf(input: InputObject): Vector2
	return Vector2.new(input.Position.X, input.Position.Y)
end

function ItemDrag.start(with: Handlers)
	handlers = with
	UserInputService.InputBegan:Connect(function(input)
		local touch = input.UserInputType == Enum.UserInputType.Touch
		if press or not (touch or input.UserInputType == Enum.UserInputType.MouseButton1) or not with.may() then
			return
		end
		local at = pointOf(input)
		local source = sourceAt(at)
		if not source then
			return
		end
		local p: Press = { input = input, touch = touch, source = source, start = at, at = at, moved = false, dragging = false }
		press = p
		if touch then
			task.delay(REST, function()
				if press == p and not p.dragging then
					pick(p)
				end
			end)
		end
	end)
	UserInputService.InputChanged:Connect(function(input)
		local p = press
		if not p then
			return
		end
		if p.touch then
			if input ~= p.input then
				return
			end
		elseif input.UserInputType ~= Enum.UserInputType.MouseMovement then
			return
		end
		p.at = pointOf(input)
		if not p.moved and (p.at - p.start).Magnitude > (if p.touch then FINGER_MOVE else MOUSE_MOVE) then
			p.moved = true
			if not p.dragging then
				if p.touch and p.source.list then
					press = nil -- it scrolls
					return
				end
				pick(p)
			end
		end
		if p.dragging then
			with.moved(p.at)
		end
	end)
	UserInputService.InputEnded:Connect(function(input)
		local p = press
		if p and (input == p.input or (not p.touch and input.UserInputType == Enum.UserInputType.MouseButton1)) then
			finish(if input.UserInputState == Enum.UserInputState.Cancel then nil else pointOf(input))
		end
	end)
	UserInputService.WindowFocusReleased:Connect(function()
		finish(nil)
	end)
end

return ItemDrag
