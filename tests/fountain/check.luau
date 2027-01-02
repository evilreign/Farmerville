-- The fountain in the middle of the market (src/server/World/Fountain.luau, src/client/Fountain.luau), in the real market with the
-- model at the size it has in its file.
--   lune run tests/fountain/check.luau
local T = require("../village_props/world")
local fs = require("@lune/fs")
local process = require("@lune/process")
local Vector3 = T.Vector3
local failed = 0
local function check(ok: boolean, what: string)
	print((if ok then "ok    " else "FAIL  ") .. what)
	if not ok then
		failed += 1
	end
end

local props = T.category("Props")
for _, file in fs.readDir("assets/Props") do
	if string.match(file, "%.glb$") and not string.match(file, "^FarmPack_") and file ~= "Market_Fountain_Grand.glb" then
		for name, parts in T.readGlb("assets/Props/" .. file) do
			T.template(props, name, parts)
		end
	end
end
local world = T.Instance.new("Folder")
world.Name = "World"
world.Parent = T.place
T.load(T.node("src/server/World/Market")).build(world)
local decor = world.Market.Decor
local Fountain = T.load(T.node("src/server/World/Fountain"))
local function count()
	local n = 0
	for _, d in decor:GetChildren() do
		n += if d.Name == "Fountain" then 1 else 0
	end
	return n
end
check(count() == 1 and decor.Fountain:FindFirstChild("Mosaic", true) == nil, "without the new model the old fountain stands there")
local paving = world.Market.Paving
check(paving:FindFirstChild("Flagstone") == nil, "no loose stones are laid round it")
for _ = 1, 3 do -- as in a world from an older bake
	local stone = T.Instance.new("Part")
	stone.Name = "Flagstone"
	stone.Parent = paving
end
Fountain.ensure()
check(count() == 1, "and stays when the server starts")
check(paving:FindFirstChild("Flagstone") == nil and paving:FindFirstChild("PlazaFloor") ~= nil, "the stones of an older bake go, the brick floor stays")

T.template(props, "Market_Fountain_Grand", T.readGlb("assets/Props/Market_Fountain_Grand.glb").Market_Fountain_Grand)
Fountain.ensure()
local f = decor.Fountain
check(count() == 1 and f:FindFirstChild("Mosaic", true) ~= nil, "once imported, the new one takes its place")
Fountain.ensure()
check(decor.Fountain == f, "and a second start leaves it alone")

local seen, walls, lights = {}, 0, 0
for _, d in f:GetDescendants() do
	if d:IsA("MeshPart") then
		table.insert(seen, d)
	elseif d.Name == "Wall" then
		walls += 1
		check(d.CanCollide and d.Transparency == 1, "a wall to bump into")
	elseif d:IsA("PointLight") then
		lights += 1
	end
end
local lo, hi = T.bounds(seen, T.CFrame.new())
check(math.abs(lo.X + hi.X) < 0.1 and math.abs(lo.Z + hi.Z) < 0.1, "it stands in the middle")
check(math.abs(lo.Y - 0.15) < 0.01, "and on the brick floor")
check(hi.X < 12.6 and hi.Z < 12.6, string.format("it is %.1f wide and %.1f high", hi.X - lo.X, hi.Y - lo.Y))
check(walls == 30 and lights == 10, "walls and lights are there")
for _, d in seen do
	check(not d.CanCollide, d.Name .. " itself is not in the way")
end
check(math.abs(f.Basin.Size.X - 24.74) < 0.03, string.format("the client's WIDTH fits the basin (%.2f)", f.Basin.Size.X))
-- Nothing that was there before is swallowed by the wider steps
for _, d in decor:GetChildren() do
	if d ~= f and d:IsA("Model") then
		local a, b = T.bounds(T.partsOf(d), T.CFrame.new())
		local near = Vector3.new(math.clamp(0, a.X, b.X), 0, math.clamp(0, a.Z, b.Z)).Magnitude
		if near < 13 then
			check(false, d.Name .. " stands in the fountain")
		end
	end
end
print(if failed == 0 then "all good" else failed .. " failed")
process.exit(if failed == 0 then 0 else 1)
