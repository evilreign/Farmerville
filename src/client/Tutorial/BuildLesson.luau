--!strict
-- The lesson about build mode (docs/TUTORIAL.md): every button, one at a time, with things to
-- practise on that only this player sees (Build/Practice.luau). Their own farm is out of reach
-- until it is over, so nothing of theirs can be moved or lost.
--   BuildLesson.start()   once, from App, after Guide.start
--
-- It comes the first time a player is in build mode with empty hands, once the tutorial for new
-- players is over. The "?" on the board starts it again, or ends it while it runs, and so does
-- the X on the note. Whoever leaves build mode half way goes on from there next time.
local GuiService = game:GetService("GuiService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local UserInputService = game:GetService("UserInputService")

local Catalog = require(ReplicatedStorage:WaitForChild("Shared").Config.Catalog)

local Context = require(script.Parent.Parent.Context)
local Net = require(script.Parent.Parent.Net)
local State = require(script.Parent.Parent.State)
local BuildMode = require(script.Parent.Parent.Build.BuildMode)
local ButtonHint = require(script.Parent.Parent.UI.ButtonHint)
local C = require(script.Parent.Parent.UI.Components)
local TutorialCard = require(script.Parent.Parent.UI.TutorialCard)
local Guide = require(script.Parent.Guide)
local Pointer = require(script.Parent.Pointer)

local BuildLesson = {}

local LOOK_SECONDS = 0.1
local PRAISE_SECONDS = 0.9 -- "Well done!" between two steps
local HELP_SECONDS = 8 -- looking for the thing to click; then it is selected for them
local CALM_SECONDS = 0.6 -- with empty hands, before it begins by itself
local DRAGGED = 4 -- studs that count as having moved it
local GNOME, FENCE = "deco_gnome", "fence_t2"
local INVENTORY = { [GNOME] = 1, [FENCE] = 3 }

export type Device = "touch" | "keys" | "pad"
-- What to do now: a button to press, a place in the world, or only words.
export type Hint = { text: string, detail: string?, picture: string?, button: GuiObject?, at: Vector3?, label: string?, model: Model?, picked: Model?, key: string? }
-- model: the thing to click or look at. picked: it is, and the hint is about it.
-- key: the gamepad's own button for it; without one, `button` is chosen and A presses it.
-- s: build mode's session. did(what): since the step began.
type Look = { s: any, practice: any, device: Device, did: (what: string) -> boolean, from: Vector3? }
-- onBoard: it is about the board, so what is selected is let go of. Its buttons take the note's room.
type Step = { id: string, onBoard: boolean?, done: (look: Look) -> boolean, hint: (look: Look) -> Hint }

---------------------------------------------------------------------------
-- Finding what to point at
---------------------------------------------------------------------------
local function find(name: string, inside: string?): GuiObject?
	local gui = Context.playerGui
	local root: Instance? = gui and gui:FindFirstChild("FV_Build")
	if root and inside then
		root = root:FindFirstChild(inside, true)
	end
	for _, d in if root then root:GetDescendants() else {} do
		if d.Name == name and d:IsA("GuiObject") and ButtonHint.isShown(d) then
			return d
		end
	end
	return nil
end

-- A button of the selected item: over the item with a mouse, else at the edge of the screen.
local function action(name: string): GuiObject?
	local gui = Context.playerGui
	local bar = gui and gui:FindFirstChild("FV_ActionBar")
	local button = bar and bar:FindFirstChild(name, true)
	return if button and button:IsA("GuiObject") then button else find(name, "TouchActions")
end

local function press(look: Look, words: string, button: GuiObject?, detail: string?): Hint
	return { text = words, detail = if look.device == "pad" then "Press A" else detail, button = button }
end

-- By key on a computer and a gamepad, by button on a touch screen.
-- picture: of the key and of the gamepad's button (UI/KeyPictures.luau).
local function key(look: Look, touch: string, button: string, keys: string, pad: string, sign: string, picture: { [string]: string }?): Hint
	if look.device == "touch" then
		return { text = touch, button = find(button, "TouchControls") }
	end
	return { text = if look.device == "pad" then pad else keys, button = find(sign, "Keys"), picture = picture and picture[look.device] }
end

local function cancelHint(look: Look, sign: string): Hint
	return key(look, "Tap the cross", "Cancel", "Press X", "Press B", sign, { keys = "key:X", pad = "pad:B" })
end

-- What a gamepad presses for the selected item.
local PAD: { [string]: { string } } = {
	Move = { "RT", "Press RT to pick it up" },
	Turn = { "RB", "Press RB to turn it" },
	Store = { "Y", "Press Y to store it" },
	Gate = { "X", "Press X for a gate" },
}

local function pick(look: Look, id: string, words: string, detail: string?): Hint
	local s = look.s
	if s.mode ~= "select" then
		return cancelHint(look, if s.mode == "fence" then "Stop" else "Cancel") -- something else is in their hand
	end
	return press(look, words, find("Slot_" .. id) or find("All", "Tabs"), detail)
end

local function putDown(look: Look): Hint
	if not look.s.valid then
		return { text = "Move it onto your grass" }
	end
	return key(look, "Tap the check mark", "Confirm", "Click to put it down", "Press RT to put it down", "Place")
end

local function steer(look: Look, more: string?): Hint
	return {
		text = if look.device == "touch" then "Walk or look around to move it" elseif look.device == "pad" then "Look around to move it" else "Move it with your mouse",
		detail = if look.device == "touch" then "You can also drag it with a finger." else more,
	}
end

local function holdsGnome(look: Look): boolean
	local s = look.s
	return (s.mode == "place" and s.itemId == GNOME) or s.mode == "move" or s.mode == "drag"
end

-- Leads to `name`, a button of the thing that was placed, whatever they are doing now.
local function onPlaced(look: Look, id: string, word: string, name: string, words: string, detail: string?): Hint
	local s = look.s
	local model: Model? = look.practice:find(id)
	if not model then
		if id == FENCE then
			return BuildLesson.STEPS.fence.hint(look)
		elseif holdsGnome(look) then
			return putDown(look)
		end
		return pick(look, id, "Pick the " .. word)
	elseif s.mode ~= "select" then
		return cancelHint(look, if s.mode == "fence" then "Stop" else "Cancel")
	elseif s.selected and s.selected.model == model then
		if look.device == "pad" then
			return { text = PAD[name][2], detail = detail, button = action(name), key = PAD[name][1], picked = model }
		end
		local hint = press(look, words, action(name), detail)
		hint.picked = model
		return hint
	end
	local verb = if look.device == "touch" then "Tap" else "Click"
	return {
		text = if look.device == "pad" then "Look at the " .. word .. " and press RT" else string.format("%s the %s", verb, word),
		model = model,
		at = model:GetPivot().Position + Vector3.new(0, 5, 0),
		label = if look.device == "pad" then "Look here" else verb .. " here",
	}
end

---------------------------------------------------------------------------
-- The steps
---------------------------------------------------------------------------
local ORDER: { Step } = {
	{
		id = "pick",
		done = function(look)
			return holdsGnome(look) or look.practice:find(GNOME) ~= nil
		end,
		hint = function(look)
			return pick(look, GNOME, "Pick the gnome", "This is just practice. Your farm stays the same.")
		end,
	},
	{
		id = "steer",
		done = function(look)
			local s = look.s
			return look.practice:find(GNOME) ~= nil or (holdsGnome(look) and s.valid and s.lastCF ~= nil and look.from ~= nil and (s.lastCF.Position - look.from).Magnitude >= DRAGGED)
		end,
		hint = function(look)
			return if holdsGnome(look) then steer(look) else pick(look, GNOME, "Pick the gnome")
		end,
	},
	{
		id = "turn",
		done = function(look)
			return look.did("Turn")
		end,
		hint = function(look)
			if holdsGnome(look) then
				return key(look, "Tap here to turn it", "TurnRight", "Press R to turn it", "Press RB to turn it", "Turn", { keys = "key:R" })
			end
			return onPlaced(look, GNOME, "gnome", "Turn", "Press Turn")
		end,
	},
	{
		id = "place",
		done = function(look)
			return look.practice:find(GNOME) ~= nil
		end,
		hint = function(look)
			return if holdsGnome(look) then putDown(look) else pick(look, GNOME, "Pick the gnome")
		end,
	},
	{
		id = "move",
		done = function(look)
			return look.did("Move")
		end,
		hint = function(look)
			local s = look.s
			if s.mode == "move" and s.moving then
				local moved = s.lastCF and (s.lastCF.Position - s.moving.model:GetPivot().Position).Magnitude >= 1
				return if moved then putDown(look) else steer(look)
			end
			return onPlaced(look, GNOME, "gnome", "Move", "Press Move", if look.device == "keys" then "Or hold the mouse on it and drag." else nil)
		end,
	},
	{
		id = "cancel",
		done = function(look)
			return look.did("Cancel")
		end,
		hint = function(look)
			if holdsGnome(look) then
				local hint = cancelHint(look, "Cancel")
				hint.detail = "It goes back to where it was."
				return hint
			end
			return onPlaced(look, GNOME, "gnome", "Move", "Press Move again")
		end,
	},
	{
		id = "store",
		done = function(look)
			return look.did("Store")
		end,
		hint = function(look)
			return onPlaced(look, GNOME, "gnome", "Store", "Press Store", "It goes back in your bag.")
		end,
	},
	{
		id = "fences",
		onBoard = true,
		done = function(look)
			return look.did("Tab_Fence")
		end,
		hint = function(look)
			return press(look, "Press this to see fences", find("Fence", "Tabs"), "These buttons sort your things.")
		end,
	},
	{
		id = "fence",
		done = function(look)
			return look.practice:find(FENCE) ~= nil
		end,
		hint = function(look)
			local s = look.s
			if s.mode ~= "fence" or not s.fence then
				return pick(look, FENCE, "Pick the fence")
			elseif not s.fence:hasStart() then
				if s.fence.finish and not s.fence.cursorValid then
					return { text = "Move it onto your grass" }
				end
				return key(look, "Tap the check mark to start", "Confirm", "Click the grass to start a fence", "Press RT to start a fence", "Start / end")
			elseif s.fence.sections < 1 or not s.fence.runValid then
				return { text = if look.device ~= "keys" then "Look to the side to make it longer" else "Move the mouse to make it longer" }
			elseif s.fence.sections > look.practice:count(FENCE) then
				return { text = "Too long! Make it shorter" }
			end
			return key(look, "Tap the check mark to end it", "Confirm", "Click to end it", "Press RT to end it", "Start / end")
		end,
	},
	{
		id = "gate",
		done = function(look)
			return look.did("SetGate")
		end,
		hint = function(look)
			return onPlaced(look, FENCE, "fence", "Gate", "Press Gate", "It puts a gate in the fence.")
		end,
	},
	{
		id = "decor",
		onBoard = true,
		done = function(look)
			return look.did("Tab_Decor")
		end,
		hint = function(look)
			return press(look, "Press this to see decorations", find("Decor", "Tabs"))
		end,
	},
	{
		id = "snap",
		onBoard = true,
		done = function(look)
			return look.did("Snap")
		end,
		hint = function(look)
			return press(look, "Press Snap", find("Snap"), "It lines things up. Off puts them anywhere.")
		end,
	},
	{
		id = "leave",
		onBoard = true,
		done = function()
			return false -- leaving build mode is the end of it
		end,
		hint = function(look)
			if look.s.mode ~= "select" then
				return cancelHint(look, if look.s.mode == "fence" then "Stop" else "Cancel")
			end
			return press(look, "Press Done to leave", find("Done"), "Press ? to see this again.")
		end,
	},
}
BuildLesson.STEPS = {} :: { [string]: Step }
for _, step in ORDER do
	BuildLesson.STEPS[step.id] = step
end
BuildLesson.ORDER = ORDER

---------------------------------------------------------------------------
-- Running it
---------------------------------------------------------------------------
type Run = { practice: any, before: { [string]: number }, from: Vector3?, praiseUntil: number?, seeking: number?, chosen: GuiObject? }
local run: Run? = nil
local at = 1 -- the step they are at, also while they are out of build mode
local had = false -- finished or closed since they joined
local calmSince: number? = nil

local function deviceOf(s: any): Device
	return if s.touchMode then "touch" elseif s.padMode then "pad" else "keys"
end

local function isMainOver(): boolean
	return State.received and not Guide.isRunning()
end

local function hide()
	TutorialCard.hide()
	Pointer.set(nil)
	ButtonHint.set(nil)
end

local function stop()
	local this = run
	if not this then
		return
	end
	run = nil
	calmSince = nil
	if this.chosen and GuiService.SelectedObject == this.chosen then
		GuiService.SelectedObject = nil
	end
	-- If the main tutorial has begun, the note is its own now.
	if not Guide.isRunning() then
		hide()
	end
	local s = BuildMode.getSession()
	if s and s.practice == this.practice then
		BuildMode.stopPractice()
	end
end

-- Seen to the end, or closed: it doesn't come by itself again.
local function finish()
	stop()
	at = 1
	if had or State.current.buildLesson then
		return
	end
	had = true
	task.spawn(function()
		for _ = 1, 4 do
			if Net.request("BuildLessonDone", {}).ok then
				return
			end
			task.wait(3)
		end
	end)
end

local function goTo(index: number)
	local this = run :: Run
	at = index
	this.before = table.clone(this.practice.did)
	this.from = nil
	this.praiseUntil = nil
	if ORDER[index].onBoard then
		BuildMode.selectPractice(nil)
	end
end

local function begin()
	local practice = BuildMode.startPractice(INVENTORY)
	if practice then
		run = { practice = practice, before = {}, from = nil, praiseUntil = nil, seeking = nil, chosen = nil }
	end
end

-- On a phone the note stays left of the buttons at the edge.
local function noteLimit(device: Device): number?
	local camera = workspace.CurrentCamera
	if device ~= "touch" or not camera or camera.ViewportSize.Y > camera.ViewportSize.X then
		return nil
	end
	local left = math.huge
	for _, name in { "TouchActions", "TouchControls" } do
		local panel = find(name)
		if panel then
			left = math.min(left, panel.AbsolutePosition.X / C.currentScale)
		end
	end
	return if left < math.huge then left - 20 else nil
end

local function show(look: Look, hint: Hint, praise: boolean)
	local this = run :: Run
	TutorialCard.show({
		step = string.format("%d of %d", at, #ORDER),
		text = if praise then "Well done!" else hint.text,
		detail = if praise then nil else hint.detail,
		picture = if praise then nil else hint.picture,
		onClose = finish,
		right = noteLimit(look.device),
	})
	local button = if praise then nil else hint.button
	ButtonHint.set(button, if button then (if look.device == "touch" then "Tap here" elseif look.device == "pad" and button:IsA("TextButton") then "Press " .. (hint.key or "A") else "Here") else nil, TutorialCard.bounds)
	Pointer.set(if praise then nil else hint.at, hint.label)
	-- A gamepad gets the button chosen for it, and lets go of it when there is none.
	local choose = if look.device == "pad" and not hint.key and button and button:IsA("TextButton") then button else nil
	if this.chosen ~= choose then
		if this.chosen and GuiService.SelectedObject == this.chosen then
			GuiService.SelectedObject = nil
		end
		this.chosen = choose
	end
	if choose and GuiService.SelectedObject ~= choose then
		GuiService.SelectedObject = choose
	end
end

local function tick()
	local s = BuildMode.getSession()
	local this = run
	BuildMode.setHelpShown(isMainOver() and s ~= nil and s.plotModel ~= nil and BuildMode.isHome())
	if not this then
		-- By itself: the first time, and never on top of something they are doing.
		if had or not s or State.current.buildLesson or not isMainOver() or not s.plotModel or not BuildMode.isHome() or s.mode ~= "select" or s.selected or s.busy or s.drag then
			calmSince = nil
			return
		end
		calmSince = calmSince or os.clock()
		if os.clock() - (calmSince :: number) >= CALM_SECONDS then
			begin()
		end
		return
	end
	if not s or s.practice ~= this.practice or not isMainOver() then
		stop() -- they are placing something of their own, or the tutorial has begun
		return
	end
	local look: Look = {
		s = s,
		practice = this.practice,
		device = deviceOf(s),
		did = function(what)
			return (this.practice.did[what] or 0) > (this.before[what] or 0)
		end,
		from = this.from,
	}
	if not this.from and s.lastCF and holdsGnome(look) and s.valid then
		this.from = s.lastCF.Position
	end
	local step = ORDER[at]
	if not this.praiseUntil and step.done(look) then
		this.praiseUntil = os.clock() + PRAISE_SECONDS
	end
	if this.praiseUntil and os.clock() >= this.praiseUntil then
		look.from = nil
		repeat -- past what they have done already, such as putting it down early
			goTo(at + 1)
			step = ORDER[at]
		until not step.done(look)
	end
	local hint = step.hint(look)
	this.practice.wanted = hint.model or hint.picked
	this.seeking = if hint.model then this.seeking or os.clock() else nil
	if hint.model and os.clock() - (this.seeking :: number) >= HELP_SECONDS then
		BuildMode.selectPractice(hint.model)
		this.seeking = nil
	end
	show(look, hint, this.praiseUntil ~= nil)
end

function BuildLesson.start()
	assert(Catalog.get(GNOME) and Catalog.get(FENCE), "the things to practise with are gone")
	BuildMode.onHelp = function()
		if run then
			finish()
		elseif isMainOver() and BuildMode.isHome() then
			local s = BuildMode.getSession()
			if s and not s.busy then
				at = 1
				begin()
			end
		end
	end
	local function loop()
		while BuildMode.active do
			local ok, err = pcall(tick)
			if not ok then
				warn("[Farmerville] The build lesson stopped:", err)
				finish()
				return
			end
			task.wait(LOOK_SECONDS)
		end
	end
	BuildMode.Changed:Connect(function(active)
		calmSince = nil
		if active then
			task.spawn(loop)
		elseif run then
			if at == #ORDER then
				finish()
			else
				stop() -- it goes on from this step next time
			end
		end
	end)
end

return BuildLesson
