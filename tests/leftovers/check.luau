-- What a live server takes out of ReplicatedStorage as it starts (server/StudioLeftovers.luau).
--   lune run tests/leftovers/check.luau
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local Instance = require("@lune/roblox").Instance

local failed = 0
local function check(name: string, ok: boolean)
	print((if ok then "ok    " else "FAIL  ") .. name)
	failed += if ok then 0 else 1
end
local function add(class: string, name: string, parent: any): any
	local made = Instance.new(class)
	made.Name, made.Parent = name, parent
	return made
end

local function run(studio: boolean): (any, number, any)
	local storage = Instance.new("Folder")
	local animals = add("Folder", "Animals", add("Folder", "Assets", storage))
	local clips = add("Folder", "Clips", animals)
	for _, name in { "Cow_Walk", "Cow_New" } do
		add("Folder", "Curve", add("CurveAnimation", name, clips))
	end
	local cow = add("Model", "Cow_Holstein", animals)
	add("CFrameValue", "Hips", add("Folder", "InitialPoses", cow))
	add("MeshPart", "Body", cow)
	local shared = add("Folder", "Shared", storage)
	local own = Instance.new("Folder") -- ServerStorage
	add("StringValue", "1", add("Folder", "Moved", add("Folder", "MapEdits", own)))
	add("ModuleScript", "Animals", shared)
	local gone = luau.load(fs.readFile("src/server/StudioLeftovers.luau"), { environment = {
		game = { GetService = function(_, name)
			return if name == "ReplicatedStorage" then storage elseif name == "ServerStorage" then own else { IsStudio = function()
				return studio
			end }
		end },
		require = function()
			return { clipSource = function(species, clip)
				return if species == "Cow" and clip == "Walk" then "rbxassetid://1" else clips:FindFirstChild(species .. "_" .. clip)
			end }
		end,
	} :: any })().clear()
	return animals, gone, own
end

local animals, gone, own = run(false)
check("live: an uploaded clip goes, one without an id stays", animals.Clips:FindFirstChild("Cow_Walk") == nil and animals.Clips:FindFirstChild("Cow_New") ~= nil)
check("live: the importer's poses go, the animal stays", animals.Cow_Holstein:FindFirstChild("InitialPoses") == nil and animals.Cow_Holstein:FindFirstChild("Body") ~= nil)
check("live: the list of what was changed by hand in the world goes", #own:GetChildren() == 0)
check("live: it counts them", gone == 7)
animals, gone, own = run(true)
check("Studio: everything stays", gone == 0 and #own:GetChildren() == 1 and #animals.Clips:GetChildren() == 2 and animals.Cow_Holstein:FindFirstChild("InitialPoses") ~= nil)
if failed > 0 then
	error(failed .. " failed")
end
print("all good")
