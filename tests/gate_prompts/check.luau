-- Who gets the E button beside a gate: the real src/client/GatePrompts.luau on pretend prompts.
--   lune run tests/gate_prompts/check.luau
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local roblox = require("@lune/roblox")
local Vector3, Enum = roblox.Vector3, roblox.Enum

local failed = 0
local function check(name: string, ok: boolean, detail: any?)
	print((if ok then "ok    " else "FAIL  ") .. name .. (if detail ~= nil and not ok then "  (" .. tostring(detail) .. ")" else ""))
	if not ok then
		failed += 1
	end
end

local BarnGate = luau.load(fs.readFile("src/shared/BarnGate.luau"), { debugName = "BarnGate" })()
local WATER = "FV_WaterPrompt"
local tagged: { [string]: { any } } = {}
local paths: { [string]: any } = { BarnGate = BarnGate, Water = { PROMPT_TAG = WATER } }
local node: any
node = function(name: string)
	return { name = name, WaitForChild = function(_, child)
		return node(child)
	end }
end
local services = {
	CollectionService = { GetTagged = function(_, tag)
		return tagged[tag] or {}
	end },
	ProximityPromptService = {},
	ReplicatedStorage = node("ReplicatedStorage"),
}
local Prompts = luau.load(fs.readFile("src/client/GatePrompts.luau"), {
	debugName = "GatePrompts",
	environment = { Enum = Enum, Vector3 = Vector3, math = math, workspace = {}, game = { GetService = function(_, name)
		return services[name]
	end }, require = function(at)
		return paths[at.name]
	end },
})()

local function prompt(tag: string, x: number, reach: number): any
	local attributes = {}
	local one: any = { Enabled = true, KeyboardKeyCode = Enum.KeyCode.E, MaxActivationDistance = reach }
	one.Parent = { Position = Vector3.new(x, 0, 0), IsA = function(_, class)
		return class == "BasePart"
	end }
	function one:IsA(class)
		return class == "ProximityPrompt"
	end
	function one:IsDescendantOf()
		return true
	end
	function one:GetAttribute(name)
		return attributes[name]
	end
	function one:SetAttribute(name, value)
		attributes[name] = value
	end
	tagged[tag] = tagged[tag] or {}
	table.insert(tagged[tag], if tag == BarnGate.TAG then { FindFirstChildWhichIsA = function()
		return one
	end, GetAttribute = function()
		return one.open
	end } else one)
	return one
end
local function at(x: number)
	Prompts.update(Vector3.new(x, 0, 0))
end

local gate = prompt(BarnGate.TAG, 0, BarnGate.REACH)
local cow = prompt(BarnGate.RIVAL_TAG, 8, 10)
local function shown(): string
	return (if gate.MaxActivationDistance > 0 then "gate " else "") .. (if cow.MaxActivationDistance > 0 then "cow" else "")
end
at(4)
check("as close to both: the gate", shown() == "gate ", shown())
at(4.3)
check("a little closer to the animal: still the gate", shown() == "gate ", shown())
at(7)
check("clearly closer to the animal: the animal", shown() == "cow", shown())
at(12)
check("only the animal in reach: both have their reach back", shown() == "gate cow", shown())
check("  the same as before", gate.MaxActivationDistance == BarnGate.REACH and cow.MaxActivationDistance == 10)
at(8.8)
check("at the very edge of the gate: the animal", shown() == "cow", shown())

local changes, last = 0, nil
for i = 0, 200 do
	at(4.45 + 0.1 * (i % 2))
	if last and shown() ~= last then
		changes += 1
	end
	last = shown()
end
check("no flicker between the two", changes <= 1, changes)

at(2)
check("a shut gate: the gate", shown() == "gate ", shown())
gate.open = true
at(2)
check("  and when it is open: the animal", shown() == "cow", shown())
gate.open = false
at(2)
cow:SetAttribute("FV_WasReach", 0) -- picked up in build mode while the gate had the button
at(2)
check("picked up meanwhile: it gets its reach back when it is put down", cow:GetAttribute("FV_WasReach") == 10 and cow.MaxActivationDistance == 0)
cow.MaxActivationDistance = 10
cow:SetAttribute("FV_WasReach", nil)

at(2)
gate.Enabled = false -- held open for a pen
at(2)
check("a gate that is held open takes nothing", cow.MaxActivationDistance == 10)
gate.Enabled = true

cow.Enabled = false
local trough = prompt(WATER, 5, 9)
local others = prompt(WATER, 3, 0)
at(2)
check("a trough waits for the gate too", trough.MaxActivationDistance == 0 and gate.MaxActivationDistance == 9)
Prompts.update(nil)
check("without a character everything is back", trough.MaxActivationDistance == 9)
check("somebody else's trough stays hidden", others.MaxActivationDistance == 0)

print(if failed == 0 then "All fine." else failed .. " failed.")
if failed > 0 then
	error("failed")
end
