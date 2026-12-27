--!strict
-- How to play Roblox at all, for someone who never has: walk, look, jump, zoom, use a prompt,
-- press a button, close a window, and where Roblox's own menu is. It comes before the farm's
-- tutorial, for whoever asks for it (UI/PlayedBefore.luau).
--   Basics.look(player, dt) -> View?   what to show now; nil when all of it is done
--   Basics.stop()
--
-- Guide.luau calls look() a few times a second. A step ends when the player has done it, or by
-- itself after a while, so that nobody is ever stuck in one.
local GuiService = game:GetService("GuiService")
local UserInputService = game:GetService("UserInputService")

local Context = require(script.Parent.Parent.Context)
local Hud = require(script.Parent.Parent.UI.Hud)
local Theme = require(script.Parent.Parent.UI.Theme)
local Window = require(script.Parent.Parent.UI.Window)
local Hands = require(script.Parent.Hands)
local Tips = require(script.Parent.Tips)

local Basics = {}

Basics.STEPS = { "walk", "look", "jump", "zoom", "prompt", "bag", "close", "menu" }

local GIVE_UP_SECONDS = 40 -- in one step
local PRAISE_SECONDS = 1.3
local WALK = 14 -- studs
local LOOK = math.rad(100) -- turned in all
local ZOOM = 5 -- studs nearer or further away
local BALL_AWAY, BALL_REACH = 16, 9 -- studs to the ball with the practice prompt, and from it that the prompt shows
local STEP_UP = 3 -- studs the ground may be higher or lower there

export type View = {
	step: string, -- "2 of 8"
	text: string,
	detail: string?,
	picture: string?, -- KeyPictures
	finger: string?, -- FingerHint
	hint: string?, -- a button on the left
	button: GuiObject?, -- or any other one, with its words
	buttonText: string?,
	at: Vector3?, -- the marker in the world
	label: string?,
}
type Body = { root: BasePart, humanoid: Humanoid, camera: Camera }
type Run = {
	index: number,
	since: number, -- seconds in this step
	praise: number?, -- seconds of it left
	sum: number, -- walked or turned so far
	before: any, -- where they were, or looked, at the last look
	jumped: boolean,
	menu: string?, -- "open" once Roblox's menu has been opened, "closed" after that
	ball: BasePart?,
	pressed: boolean,
	connections: { RBXScriptConnection },
}
local run: Run? = nil

local function dropBall(r: Run)
	if r.ball then
		r.ball:Destroy()
		r.ball = nil
	end
end

function Basics.stop()
	if run then
		dropBall(run)
		for _, connection in run.connections do
			connection:Disconnect()
		end
		run = nil
	end
end

local function start(): Run
	local r: Run = { index = 1, since = 0, praise = nil, sum = 0, before = nil, jumped = false, menu = nil, ball = nil, pressed = false, connections = {} }
	table.insert(r.connections, GuiService.MenuOpened:Connect(function()
		r.menu = "open"
	end))
	table.insert(r.connections, GuiService.MenuClosed:Connect(function()
		r.menu = if r.menu then "closed" else nil
	end))
	table.insert(r.connections, UserInputService.JumpRequest:Connect(function()
		r.jumped = true
	end))
	return r
end

local function flat(v: Vector3): Vector3
	return v * Vector3.new(1, 0, 1)
end

-- Open ground near the player that they can walk to in a straight line. nil: there is none.
local function placeForBall(body: Body): Vector3?
	local from = body.root.Position
	local params = RaycastParams.new()
	params.FilterType = Enum.RaycastFilterType.Exclude
	params.FilterDescendantsInstances = { body.root.Parent :: Instance }
	params.RespectCanCollide = true
	local under = workspace:Raycast(from, Vector3.new(0, -12, 0), params)
	local ahead = flat(body.camera.CFrame.LookVector)
	if not under or ahead.Magnitude < 0.01 then
		return nil
	end
	for i = 0, 7 do
		local turn = (if i % 2 == 0 then 1 else -1) * math.ceil(i / 2) * math.pi / 4 -- ahead first, behind last
		local way = CFrame.Angles(0, turn, 0) * ahead.Unit * BALL_AWAY
		local ground = workspace:Raycast(from + way + Vector3.new(0, 4, 0), Vector3.new(0, -16, 0), params)
		if ground and math.abs(ground.Position.Y - under.Position.Y) < STEP_UP and not workspace:Raycast(from, way * 1.15, params) then
			return ground.Position
		end
	end
	return nil
end

local function makeBall(r: Run, at: Vector3)
	local ball = Instance.new("Part")
	ball.Name = "FV_PracticeBall"
	ball.Shape = Enum.PartType.Ball
	ball.Size = Vector3.new(3, 3, 3)
	ball.Position = at + Vector3.new(0, 2.5, 0)
	ball.Anchored = true
	ball.CanCollide = false
	ball.CanTouch = false
	ball.CanQuery = false
	ball.Material = Enum.Material.Neon
	ball.Color = Theme.Colors.gold
	local prompt = Instance.new("ProximityPrompt")
	prompt.ActionText = "Press me!"
	prompt.ObjectText = ""
	prompt.KeyboardKeyCode = Enum.KeyCode.E
	prompt.GamepadKeyCode = Enum.KeyCode.ButtonX
	prompt.HoldDuration = 0
	prompt.MaxActivationDistance = BALL_REACH
	prompt.RequiresLineOfSight = false
	prompt.Triggered:Connect(function()
		r.pressed = true
	end)
	prompt.Parent = ball
	ball.Parent = workspace
	r.ball = ball
end

-- What a step shows on each device, and whether it is done: nil means it is.
type Teach = (r: Run, body: Body, device: Tips.Device) -> View?
local teach: { [string]: Teach } = {}

local function view(text: string, more: { [string]: any }?): View
	local v: any = more or {}
	v.text = text
	return v
end

function teach.walk(r, body, device)
	local at = body.root.Position
	if r.before and body.humanoid.MoveDirection.Magnitude > 0 then
		r.sum += math.min(flat(at - r.before).Magnitude, 20) -- further is a teleport
	end
	r.before = at
	if r.sum >= WALK then
		return nil
	end
	if device == "touch" then
		return view("Put your finger here and push", { finger = "walk", detail = "You walk the way you push." })
	elseif device == "pad" then
		return view("Walk with the left stick", { picture = "stick:L" })
	end
	return view("Hold these keys to walk", { picture = "wasd" })
end

function teach.look(r, body, device)
	local way = flat(body.camera.CFrame.LookVector)
	-- The view also turns by itself on a walk.
	if r.before and body.humanoid.MoveDirection.Magnitude < 0.1 and way.Magnitude > 0.01 and r.before.Magnitude > 0.01 then
		r.sum += math.acos(math.clamp(way.Unit:Dot(r.before.Unit), -1, 1))
	end
	r.before = way
	if r.sum >= LOOK then
		return nil
	end
	if device == "touch" then
		return view("Slide your finger to look around", { finger = "look" })
	elseif device == "pad" then
		return view("Look around with the right stick", { picture = "stick:R" })
	end
	return view("Look around", { detail = "Hold the right mouse button and move the mouse.", picture = "mouse:turn" })
end

local function jumpButton(): GuiObject?
	local gui = Context.playerGui and Context.playerGui:FindFirstChild("TouchGui")
	local button = gui and gui:FindFirstChild("JumpButton", true)
	return if button and button:IsA("GuiObject") then button else nil
end

function teach.jump(r, _, device)
	if r.jumped then
		return nil
	end
	if device == "touch" then
		return view("Tap the jump button", { button = jumpButton(), buttonText = "Jump!" })
	elseif device == "pad" then
		return view("Press A to jump", { picture = "pad:A" })
	end
	return view("Press the long key to jump", { picture = "key:Space" })
end

function teach.zoom(r, body, device)
	local far = (body.camera.CFrame.Position - body.camera.Focus.Position).Magnitude
	r.before = r.before or far
	if math.abs(far - r.before) >= ZOOM then
		return nil
	end
	local detail = "See more of the farm, or look closer."
	if device == "touch" then
		return view("Move two fingers apart, or together", { finger = "zoom", detail = detail })
	elseif device == "pad" then
		return view("Push the right stick in", { picture = "stick:press", detail = detail })
	end
	return view("Turn the wheel on your mouse", { picture = "mouse:wheel", detail = detail })
end

function teach.prompt(r, body, device)
	if r.pressed then
		return nil
	end
	if not r.ball then
		local place = placeForBall(body)
		if not place then
			return nil
		end
		makeBall(r, place)
	end
	local ball = r.ball :: BasePart
	local top = ball.Position + Vector3.new(0, 4, 0)
	if (ball.Position - body.root.Position).Magnitude > BALL_REACH then
		return view("Walk to the gold ball", { at = top, label = "Walk here" })
	elseif device == "touch" then
		return view("Tap the sign on the ball", { at = top, label = "Tap it" })
	elseif device == "pad" then
		return view("Press X", { picture = "pad:X", at = top, label = "Press X" })
	end
	return view("Press E", { picture = "key:E", at = top, label = "Press E" })
end

local NOWHERE: Hands.Aim = { floor = nil, touch = false, inBarn = function()
	return false
end }

-- On a gamepad a button has to be the chosen one before A presses it.
local function choose(button: GuiObject?, device: Tips.Device)
	if button and device == "pad" and GuiService.SelectedObject == nil then
		GuiService.SelectedObject = button
	end
end

local function pressWord(device: Tips.Device): string
	return if device == "touch" then "Tap" elseif device == "pad" then "Press A on" else "Click"
end

function teach.bag(_, _, device)
	local win = Window.current
	if win and win.name == "Inventory" then
		return nil
	elseif win then
		local close = Hands.next(nil, NOWHERE)
		choose(close and close.button, device)
		return view("Close this first", { button = close and close.button, buttonText = "Close this" })
	end
	choose(Hud.button("Inventory"), device)
	return view(pressWord(device) .. " Inventory", { detail = "That is your bag. Your things are in it.", hint = "Inventory" })
end

function teach.close(_, _, device)
	if not Window.current then
		return nil
	end
	local close = Hands.next(nil, NOWHERE)
	choose(close and close.button, device)
	return view(pressWord(device) .. " the X to close it", { button = close and close.button, buttonText = "Close it" })
end

function teach.menu(r, _, device)
	if r.menu == "closed" then
		return nil
	end
	local detail = "To leave, or turn the sound down. Then close it again."
	if device == "touch" then
		return view("Tap the Roblox button", { finger = "menu", detail = detail })
	elseif device == "pad" then
		return view("Press the menu button", { picture = "pad:≡", finger = "menu", detail = detail })
	end
	return view("Press Esc for Roblox's menu", { picture = "key:Esc", finger = "menu", detail = detail })
end

local function bodyOf(player: Player): Body?
	local character = player.Character
	local root = character and character:FindFirstChild("HumanoidRootPart")
	local humanoid = character and character:FindFirstChildOfClass("Humanoid")
	local camera = workspace.CurrentCamera
	if not root or not root:IsA("BasePart") or not humanoid or not camera then
		return nil
	end
	return { root = root, humanoid = humanoid, camera = camera }
end

local function nextStep(r: Run)
	dropBall(r)
	r.index += 1
	r.since, r.sum, r.before, r.praise = 0, 0, nil, nil
	-- What they did before being asked doesn't show that they know it.
	r.jumped, r.pressed, r.menu = false, false, nil
end

function Basics.look(player: Player, dt: number): View?
	local r = run or start()
	run = r
	local count = string.format("%d of %d", math.min(r.index, #Basics.STEPS), #Basics.STEPS)
	if r.praise then
		r.praise -= dt
		if r.praise > 0 then
			return view("Well done!", { step = count })
		end
		nextStep(r)
	end
	local body = bodyOf(player)
	if not body then
		return view("One moment...", { step = count })
	end
	local device = Tips.device()
	while r.index <= #Basics.STEPS do
		local id = Basics.STEPS[r.index]
		local first = r.since == 0
		r.since += dt
		local now = if r.since < GIVE_UP_SECONDS then teach[id](r, body, device) else nil
		if now then
			now.step = string.format("%d of %d", r.index, #Basics.STEPS)
			return now
		elseif not first and r.since < GIVE_UP_SECONDS then
			dropBall(r)
			r.praise = PRAISE_SECONDS
			return view("Well done!", { step = count })
		end
		nextStep(r) -- there was nothing to do, or it took too long
	end
	Basics.stop()
	return nil
end

return Basics
