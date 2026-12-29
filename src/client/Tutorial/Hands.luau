--!strict
-- The next button to press on the screen for what a step of the tutorial wants, one at a time:
-- with the bag open, the right tab, then Place, then the spot in the barn.
--   Hands.next(want?, aim) -> Press?   nil: nothing on the screen, show the way in the world
--
-- It looks at what is open and finds buttons by the names their screens give them, so those
-- screens know nothing of the tutorial. tests/tutorial/buttons.luau checks that the names exist.
local Window = require(script.Parent.Parent.UI.Window)
local ButtonHint = require(script.Parent.Parent.UI.ButtonHint)
local AnimalPlacer = require(script.Parent.Parent.Build.AnimalPlacer)
local BuildMode = require(script.Parent.Parent.Build.BuildMode)
local Context = require(script.Parent.Parent.Context)

local Hands = {}

export type Want =
	{ kind: "place", id: string } -- an item out of the bag, into the barn
	| { kind: "animal", id: string } -- the same for an animal, by its uid
	| { kind: "move" } -- the trough the player has clicked, into the barn
	| { kind: "buy", id: string, page: string? } -- page: the tab of the shop it is on
	| { kind: "ticket" }
	| { kind: "refund" }
	| { kind: "travel" }
	| { kind: "sell" }
	| { kind: "train" }
	| { kind: "upgrade", id: string } -- a line of Config/Upgrades.luau: at its game, or at Dusty's

-- For placing. inBarn: whether a point in the world is inside the player's barn.
export type Aim = { floor: Vector3?, touch: boolean, inBarn: (Vector3) -> boolean }

-- button: what to press, or at: where to click in the world.
export type Press = { text: string, button: GuiObject?, at: Vector3?, label: string? }

local function find(root: Instance?, name: string, text: string?): GuiObject?
	if not root then
		return nil
	end
	for _, d in root:GetDescendants() do
		if d.Name == name and d:IsA("TextButton") and (not text or d.Text == text) and ButtonHint.isShown(d) then
			return d
		end
	end
	return nil
end

local function screen(name: string): Instance?
	local gui = Context.playerGui and Context.playerGui:FindFirstChild(name)
	return if gui and gui:IsA("LayerCollector") and gui.Enabled then gui else nil
end

-- One in a list that scrolls has to be in view before anything can point at it.
local function bringIntoView(button: GuiObject)
	local list = button:FindFirstAncestorWhichIsA("ScrollingFrame")
	if not list then
		return
	end
	local top, bottom = list.AbsolutePosition, list.AbsolutePosition + list.AbsoluteSize
	local from, to = button.AbsolutePosition, button.AbsolutePosition + button.AbsoluteSize
	local by = Vector2.new(
		if from.X < top.X then from.X - top.X elseif to.X > bottom.X then to.X - bottom.X else 0,
		if from.Y < top.Y then from.Y - top.Y elseif to.Y > bottom.Y then to.Y - bottom.Y else 0
	)
	if by.Magnitude > 1 then
		list.CanvasPosition += by
	end
end

local function press(button: GuiObject?, text: string): Press?
	if not button then
		return nil
	end
	bringIntoView(button)
	return { text = text, button = button }
end

-- Where to put it: the floor of the barn, and on a touch screen the button that confirms.
local function spot(aim: Aim, ghost: Vector3?, confirm: () -> GuiObject?, name: string): Press?
	if aim.touch and ghost and aim.inBarn(ghost) then
		local button = press(confirm(), name)
		if button then
			return button
		end
	end
	if aim.touch then
		return { text = "Walk or look at your barn to put it in", at = aim.floor, label = "Put it here" }
	end
	return { text = "Click the floor of your barn", at = aim.floor, label = "Click here" }
end

-- In build mode.
local function building(want: Want?, aim: Aim): Press?
	local board = screen("FV_Build")
	local s = BuildMode.getSession()
	if not board or not s then
		return nil
	end
	local ghost = if s.valid and s.lastCF then s.lastCF.Position else nil
	local function confirm(): GuiObject?
		return find(board, "Confirm")
	end
	-- On a touch screen Done is hidden while something is held.
	local function leave(): Press?
		return press(find(board, "Done"), "Press Done") or press(find(board, "Cancel"), "Tap the cross")
	end
	if want and want.kind == "place" then
		if s.mode == "place" and s.itemId == want.id then
			return spot(aim, ghost, confirm, "Tap the check mark")
		end
		return press(find(board, "Slot_" .. want.id), "Press this") or press(find(board, "All"), "Press this") or leave()
	elseif want and want.kind == "move" then
		if s.mode == "move" then
			return spot(aim, ghost, confirm, "Tap the check mark")
		end
		-- Over the trough, or on a touch screen at the edge with the other buttons.
		local move = press(find(screen("FV_ActionBar"), "Move") or find(board, "Move"), "Press Move")
		if move then
			return move
		end
		return if s.mode == "select" then nil else leave()
	end
	return leave()
end

local function placingAnimal(want: Want?, aim: Aim): Press?
	local warning = screen("FV_AnimalWarning")
	if warning then
		return press(find(warning, "Button", "Pick another spot"), "Press this")
	end
	local bar = screen("FV_AnimalPlacer")
	if not want or want.kind ~= "animal" then
		return press(find(bar, "Cancel"), "Tap the cross") or press(find(bar, "Button", "Cancel"), "Press Cancel")
	end
	return spot(aim, AnimalPlacer.aim(), function()
		return find(bar, "Confirm") or find(bar, "Button", "Place")
	end, "Tap the check mark")
end

-- Inside the card of one thing.
local function onCard(root: Instance, card: string, name: string): GuiObject?
	for _, d in root:GetDescendants() do
		if d.Name == card then
			local button = find(d, name)
			if button then
				return button
			end
		end
	end
	return nil
end

local function inWindow(want: Want?, win: any): Press?
	local root = win.holder
	local name = win.name
	local kind = if want then want.kind else nil
	if name == "Inventory" and (kind == "place" or kind == "animal") then
		local id = (want :: any).id
		local tab = if kind == "animal" then "Animals" else "Food & Water"
		return press(onCard(root, (if kind == "animal" then "Animal_" else "Inv_") .. id, "Place"), "Press Place")
			or press(find(root, "Tab_" .. tab), "Press " .. tab)
	elseif kind == "buy" then
		local w = want :: any
		local buy = press(onCard(root, "Card_" .. w.id, "Buy"), "Press Buy")
		if buy or w.page then
			buy = buy or press(find(root, "Tab_" .. w.page), "Press " .. w.page)
		end
		if buy then
			return buy
		end
	elseif kind == "upgrade" then
		local buy = onCard(root, (want :: any).id, "Buy")
		if buy and buy.Active then
			return press(buy, "Press Buy")
		end
	elseif kind == "ticket" and name == "Tickets" then
		return press(onCard(root, "Card1", "Buy"), "Press this")
	elseif kind == "refund" and name == "Tickets" then
		for _, d in root:GetDescendants() do
			if d.Name == "Refund" and d:IsA("TextButton") and d.Active and ButtonHint.isShown(d) then
				return press(d, "Press Refund")
			end
		end
	elseif kind == "travel" and name == "WorldPortal" then
		return press(find(root, "Go", "Travel"), "Press Travel")
	elseif kind == "sell" then
		local all = find(root, "Choice3")
		if all then
			return press(all, "Press this")
		end
	end
	return press(find(root, "Close"), "Close this")
end

function Hands.next(want: Want?, aim: Aim): Press?
	local result = screen("TrainingResult")
	if result then
		return press(find(result, "Done"), "Press Done")
	end
	local signUp = screen("TrainingSignUp")
	if signUp then
		local upgrade = if want and want.kind == "upgrade" and (want.id == "race" or want.id == "bull") then find(signUp, "Upgrade") else nil
		if upgrade and upgrade.Active then
			return press(upgrade, "Press Upgrade")
		end
		return if want and want.kind == "train" then press(find(signUp, "Start"), "Press this") else press(find(signUp, "Close"), "Close this")
	end
	if Window.current then
		return inWindow(want, Window.current)
	elseif AnimalPlacer.active then
		return placingAnimal(want, aim)
	elseif BuildMode.active then
		return building(want, aim)
	end
	return nil
end

-- The box that asks for a new animal's name.
function Hands.naming(): Press?
	return press(find(screen("FV_Naming"), "Confirm"), "Type a name, then press this")
end

return Hands
