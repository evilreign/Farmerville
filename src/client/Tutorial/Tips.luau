--!strict
-- The tutorial's tips about the minigames: a few words the first time something comes up, while
-- the game waits. Any key, click or tap goes on.
--   Tips.begin(step)        the tutorial (re)starts at this step (Guide)
--   Tips.step               the step they are at now (Guide)
--   Tips.wants(id)          whether to show this one
--   Tips.open(id, button?)  shows it, once; button: the bull's button to press
--   Tips.update() -> open?  every frame while one is up
--   Tips.close()            the game it was about is over
--   Tips.wait(id)           shows it and yields until they go on
--   Tips.isOpen()
--
-- Training/Lesson.luau pauses a race or a ride for them. A chase can't pause, so its tip comes
-- before it (Chase/Controller.luau).

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local UserInputService = game:GetService("UserInputService")

local Tutorial = require(ReplicatedStorage:WaitForChild("Shared").Config.Tutorial)

local TutorialCard = require(script.Parent.Parent.UI.TutorialCard)

local Tips = {}

local ARM_SECONDS = 0.9 -- keys that were already being mashed don't close it
local OPEN_SECONDS = 60 -- then it goes on by itself (less than PAUSE_LIMIT in TrainingService)

export type Device = "keys" | "touch" | "pad"
type Words = { text: string, detail: string?, low: boolean? }

-- The bull's buttons as BullRide numbers them: left, right, up, down.
local BULL_KEYS = { keys = { "A", "D", "W", "S" }, pad = { "X", "B", "Y", "A" } }

-- `step`: the step of the tutorial they belong to. They also come when it is played before that.
Tips.LIST = {
	race = {
		step = "race",
		say = function()
			return { text = "Beat the rooster!", detail = "More Speed lets you catch bigger, faster animals." }
		end,
	},
	tall = {
		step = "race",
		say = function(device)
			return {
				text = if device == "touch" then "Swipe left or right to go around" elseif device == "pad" then "D-pad left or right to go around" else "Press A or D to go around",
				detail = "It's too tall to jump.",
			}
		end,
	},
	jump = {
		step = "race",
		say = function(device)
			return {
				text = if device == "touch" then "Swipe up or tap JUMP" elseif device == "pad" then "Press A to jump" else "Press Space to jump",
				detail = "Jump at the last moment for a burst of speed.",
			}
		end,
	},
	boost = {
		step = "race",
		say = function()
			return { text = "Grab it to run faster!" }
		end,
	},
	roller = {
		step = "race",
		say = function()
			-- No second line: what swings from a bridge reaches high up the screen.
			return { text = "It moves! Go around it" }
		end,
	},
	bull = {
		step = "bull",
		say = function()
			return { text = "Stay on the bull!", detail = "More Strength lets you catch bigger, stronger animals." }
		end,
	},
	disc = {
		step = "bull",
		say = function(device, button)
			return {
				text = if device == "touch"
					then "Tap the loop when a disc lands in it"
					else string.format("Press %s when the disc is in its loop", BULL_KEYS[if device == "pad" then "pad" else "keys"][button or 1]),
				detail = "That holds you on.",
			}
		end,
	},
	grip = {
		step = "bull",
		say = function()
			return { text = "A miss costs you grip", detail = "Hit the next discs to pull yourself back up.", low = true }
		end,
	},
	catch = {
		step = "catch",
		say = function(device)
			return if device == "touch"
				then { text = "Tap the screen fast to haul it in", detail = "When it bolts, tap LEFT or RIGHT, the way it goes." }
				elseif device == "pad" then { text = "Mash A to haul it in", detail = "When it bolts, push the stick the way it goes." }
				else { text = "Mash Space to haul it in", detail = "When it bolts left press A, when it bolts right press D." }
		end,
	},
} :: { [string]: { step: string, say: (device: Device, button: number?) -> Words } }

local ON = { keys = "Press any key", touch = "Tap to go on", pad = "Press any button" }
local STICKS = { [Enum.KeyCode.Thumbstick1] = true, [Enum.KeyCode.Thumbstick2] = true, [Enum.KeyCode.Escape] = true }

Tips.step = Tutorial.DONE :: string
local shown: { [string]: boolean } = {}
local open: { card: TutorialCard.Tip, since: number, armed: boolean, gone: boolean, device: Device, listening: RBXScriptConnection }? = nil

function Tips.device(): Device
	local last = UserInputService:GetLastInputType()
	if last == Enum.UserInputType.Touch or (UserInputService.TouchEnabled and not UserInputService.KeyboardEnabled) then
		return "touch"
	end
	if string.find(last.Name, "^Gamepad") then
		return "pad"
	end
	return "keys"
end

function Tips.begin(step: string)
	Tips.step = step
	table.clear(shown)
end

function Tips.wants(id: string): boolean
	return not open and not shown[id] and Tutorial.teaches(Tips.step, Tips.LIST[id].step)
end

function Tips.open(id: string, button: number?)
	Tips.close()
	shown[id] = true
	local device = Tips.device()
	local this: any = { card = TutorialCard.tip(Tips.LIST[id].say(device, button)), since = os.clock(), armed = false, gone = false, device = device }
	-- The minigames keep their keys from everything else, but not from this.
	this.listening = UserInputService.InputBegan:Connect(function(input)
		local kind = input.UserInputType
		if not this.armed or STICKS[input.KeyCode] then
			return
		end
		if kind == Enum.UserInputType.Keyboard or kind == Enum.UserInputType.MouseButton1 or kind == Enum.UserInputType.Touch or string.find(kind.Name, "^Gamepad") then
			this.gone = true
		end
	end)
	open = this
end

function Tips.close()
	local this = open
	if this then
		open = nil
		this.listening:Disconnect()
		this.card.close()
	end
end

function Tips.update(): boolean
	local this = open
	if not this then
		return false
	end
	local passed = os.clock() - this.since
	if this.gone or passed >= OPEN_SECONDS then
		Tips.close()
		return false
	end
	if not this.armed and passed >= ARM_SECONDS then
		this.armed = true
		this.card.ready(ON[this.device])
	end
	return true
end

function Tips.wait(id: string)
	Tips.open(id)
	while Tips.update() do
		task.wait()
	end
end

function Tips.isOpen(): boolean
	return open ~= nil
end

return Tips
