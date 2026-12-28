-- Packs with one model that Studio turned round come out with their front at +Z again
-- (Assets.splitPacks), for every pack in assets/.
--   lune run tests/world2/packs.luau
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local process = require("@lune/process")
local roblox = require("@lune/roblox")
local serde = require("@lune/serde")

local CFrame, Vector3 = roblox.CFrame, roblox.Vector3
-- Lune's parts have no Position or Anchored worth using here, so the source reads CFrame instead.
local source = string.gsub(fs.readFile("src/shared/Util/Assets.luau"), "%f[%w]c%.Position", "c.Position")
local Assets = luau.load(source, {
	debugName = "Assets",
	environment = {
		Instance = roblox.Instance, CFrame = CFrame, Vector3 = Vector3, Enum = roblox.Enum, Color3 = roblox.Color3, workspace = {}, print = function() end, warn = print,
		game = { GetService = function()
			return {}
		end },
	},
	injectGlobals = true,
})()

local failed, singles, packs = 0, 0, 0
for _, folder in { "assets/World2", "assets/Decor", "assets/World1" } do
	for _, file in if fs.isDir(folder) then fs.readDir(folder) else {} do
		if not string.match(file, "Pack_.*%.glb$") then
			continue
		end
		local data = fs.readFile(folder .. "/" .. file)
		local js = serde.decode("json", string.sub(data, 21, 20 + string.unpack("<I4", data, 13)))
		for _, turned in { 0, math.pi } do
			local from = roblox.Instance.new("Folder")
			local pack = roblox.Instance.new("Model")
			pack.Name = (string.gsub(file, "%.glb$", ""))
			pack.Parent = from
			local names, count = {}, 0
			for _, n in js.nodes do
				if n.mesh and string.find(n.name, "__", 1, true) then
					local a = js.accessors[js.meshes[n.mesh + 1].primitives[1].attributes.POSITION + 1]
					local t = n.translation or { 0, 0, 0 }
					local lo, hi = Vector3.new(a.min[1] + t[1], a.min[2] + t[2], a.min[3] + t[3]), Vector3.new(a.max[1] + t[1], a.max[2] + t[2], a.max[3] + t[3])
					local p = roblox.Instance.new("MeshPart")
					p.Name, p.Size, p.CFrame = n.name, hi - lo, CFrame.Angles(0, turned, 0) * CFrame.new((lo + hi) / 2)
					p.Parent = pack
					local model = string.match(n.name, "^(.-)__")
					if not names[model] then
						names[model] = true
						count += 1
					end
				end
			end
			if count == 0 then
				continue
			end
			Assets.splitPacks(from)
			packs += 1
			singles += if count == 1 and turned ~= 0 then 1 else 0
			for _, d in from:GetDescendants() do
				if d:IsA("BasePart") and d.CFrame.LookVector.Z > -0.99 then
					print("FAIL  " .. file .. " " .. d.Name .. " is still turned")
					failed += 1
				end
			end
		end
	end
end
print(string.format("%s    %d packs, straight and turned, %d of them with one model", if failed == 0 then "ok" else "FAIL", packs / 2, singles))
process.exit(if failed == 0 and singles >= 9 then 0 else 1)
