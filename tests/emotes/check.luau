-- The wave and the dances (src/client/Emotes.luau), on a small stand-in for Roblox.
--   lune run tests/emotes/check.luau
-- 1. Every emote has a clip that Studio and the upload script can read, and an id waiting for it.
--    The dances loop without a jump; the wave ends by itself.
-- 2. Walking, jumping, sitting down or a minigame ends one; a new one takes the place of the old.
-- 3. Nothing starts on an animal, in the air or in a minigame.
-- How the menu looks: tests/menus/check.luau.
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local process = require("@lune/process")

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil and not ok then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end

local function read(path: string, env: any?): any
	return luau.load(fs.readFile(path), { debugName = path, environment = env })()
end
local UIArt = read("src/shared/Config/UIArt.luau", { Vector2 = { new = function() end }, Rect = { new = function() end } })
local clips = read("src/shared/Clips/Emotes.luau").clips
local ids = read("src/shared/Chase/AnimationIds.luau")

local clock, beat = 0, nil :: any
local states = setmetatable({}, { __index = function(_, name)
	return name
end })
local humanoid = { Health = 100, Sit = false, MoveDirection = { Magnitude = 0 }, state = "Running" }
function humanoid:GetState()
	return self.state
end
local root = { Anchored = false }
function root:IsA()
	return true
end
function root:IsDescendantOf()
	return true
end
local player = { Character = {
	FindFirstChildOfClass = function()
		return humanoid
	end,
	FindFirstChild = function()
		return root
	end,
} }
local playing, animal, free, missing = {}, nil :: any, true, false
local modules = {
	UIArt = UIArt,
	AnimationLibrary = { loadClip = function(_, name)
		if missing then
			return nil
		end
		local track = { IsPlaying = false }
		function track:Play()
			self.IsPlaying = true
			table.insert(playing, name)
		end
		function track:Stop()
			if self.IsPlaying then
				self.IsPlaying = false
				table.remove(playing, table.find(playing, name))
			end
		end
		function track:Destroy() end
		player.track = track
		return track
	end },
	Riding = { animal = function()
		return animal
	end, behind = function() end },
}
local function node(name: string): any
	return setmetatable({ name = name }, { __index = function(_, child)
		if child == "WaitForChild" then
			return function(_, wanted)
				return node(wanted)
			end
		end
		return node(child)
	end })
end
local Emotes = read("src/client/Emotes.luau", {
	game = { GetService = function(_, name)
		return if name == "RunService"
			then { Heartbeat = { Connect = function(_, f)
				beat = f
				return { Disconnect = function()
					if beat == f then
						beat = nil
					end
				end }
			end } }
			else node(name)
	end },
	workspace = {},
	script = node("Emotes"),
	Enum = { HumanoidStateType = states },
	os = { clock = function()
		return clock
	end },
	task = { delay = function(_, f)
		f()
	end },
	require = function(what)
		return modules[what.name]
	end,
})
Emotes.start(player, function()
	return free
end)
local function tick()
	clock += 1
	if beat then
		beat()
	end
end

print("-- the clips")
for _, emote in Emotes.LIST do
	local clip = clips[emote.clip]
	check(emote.name .. " has a clip and a place for its id", clip ~= nil and ids[emote.clip] ~= nil)
	check(emote.name .. (if emote.id == "wave" then " ends by itself" else " loops"), clip.loop == (emote.id ~= "wave"))
	local first, last, off = clip.keys[1].poses, clip.keys[#clip.keys].poses, 0
	for joint, pose in first do
		for i = 1, 6 do
			off = math.max(off, math.abs(pose[i] - last[joint][i]))
		end
	end
	check(emote.name .. " ends as it starts", off < 0.01, off)
end

print("-- doing one")
check("it starts", Emotes.play("disco") == nil and Emotes.current() == "disco" and playing[1] == "Emote_Disco")
tick()
check("and goes on", Emotes.current() == "disco")
check("another one takes its place", Emotes.play("hoedown") == nil and #playing == 1 and playing[1] == "Emote_Hoedown")
humanoid.MoveDirection = { Magnitude = 1 }
tick()
check("walking ends it", Emotes.current() == nil and #playing == 0 and beat == nil)
humanoid.MoveDirection = { Magnitude = 0 }
for name, set in {
	jumping = function(on)
		humanoid.state = if on then "Jumping" else "Running"
	end,
	["sitting down"] = function(on)
		humanoid.Sit = on
	end,
	["a minigame"] = function(on)
		free = not on
	end,
	["being held in place"] = function(on)
		root.Anchored = on
	end,
	["getting on an animal"] = function(on)
		animal = if on then {} else nil
	end,
} do
	Emotes.play("chicken")
	set(true)
	tick()
	check(name .. " ends it", Emotes.current() == nil and #playing == 0)
	local problem = Emotes.play("chicken")
	check(name .. ": none can start, and you hear why", type(problem) == "string" and #playing == 0)
	set(false)
end
Emotes.play("wave")
player.track.IsPlaying = false
table.clear(playing)
tick()
check("the wave is over when its clip is", Emotes.current() == nil)
missing = true
check("a clip that isn't uploaded yet says so", type(Emotes.play("wave")) == "string" and Emotes.current() == nil)

print(if failed == 0 then "All good." else failed .. " failed.")
process.exit(if failed == 0 then 0 else 1)
