-- Nothing grows through Tilly's ticket booths or stands in them, in World 1.
--   lune run tests/ticket_booths/check.luau [seeds]
-- Builds the valley with stand-ins of the right size for the models, and looks at what reaches into
-- each booth. (Lune has other random numbers than Roblox, so it tries several seeds.)
local fs = require("@lune/fs")
local luau = require("@lune/luau")
local process = require("@lune/process")
local T = require("../village_props/world")
local Vector3 = T.Vector3

-- Lune's parts have no Position. What the builders call the parts they ask for it:
local PART_NAMES = { "part", "void", "throat", "board", "glow", "d" }
local function builder(path: string): any
	local file = if fs.isFile(path .. ".luau") then path .. ".luau" else path .. "/init.luau"
	local source = fs.readFile(file)
	for _, name in PART_NAMES do
		source = string.gsub(source, "%f[%w_]" .. name .. "%.Position", name .. ".CFrame.Position")
	end
	local own = table.clone(T.env)
	own.script = T.node(path)
	return luau.load(source, { debugName = file, environment = own, injectGlobals = true })()
end

local failed = 0
local function check(ok: boolean, what: string)
	print((if ok then "ok    " else "FAIL  ") .. what)
	failed += if ok then 0 else 1
end

for _, name in { "World1", "Flowers", "Bushes", "Grass", "Lamps", "Props", "Trees", "Rocks" } do
	local into = T.category(name)
	for _, file in fs.readDir("assets/" .. name) do
		if string.match(file, "%.glb$") and not string.match(file, "^W%dPack_[BR][ua][lc]") and not string.match(file, "^FarmPack_") then
			for model, parts in T.readGlb("assets/" .. name .. "/" .. file) do
				T.template(into, model, parts)
				into:FindFirstChild(model):SetAttribute("FrontFixed", true)
			end
		end
	end
end

-- Grass blades grow on one terrain material only.
local M = T.env.Enum.Material
local blades: { any } = {}
local terrain = { FillBlock = function() end, FillBall = function() end, FillCylinder = function() end, WriteVoxels = function(_, region, size, mats)
	local from = region.CFrame.Position - region.Size / 2
	for i, plane in mats do
		for _, row in plane do
			for k, m in row do
				if m == M.Grass then
					table.insert(blades, from + Vector3.new((i - 0.5) * size, 0, (k - 0.5) * size))
				end
			end
		end
	end
end }
T.env.workspace = setmetatable({ Terrain = terrain, FindFirstChildOfClass = function(_, class)
	return if class == "Terrain" then terrain else nil
end }, { __index = T.place })

local GROWS = { Plants = true, Rocks = true, Props = true, Hub = true, Trees = true }
local BOOTH = { Vector3.new(-4.9, 0, -3.7), Vector3.new(5.7, 13, 3.9) } -- Stall_Tickets, its front at +Z

T.loaded["src/server/World/ValleyKit"] = { builder("src/server/World/ValleyKit") }
do
	local id = 1
	local Layout = T.load(T.node("src/shared/Config/World" .. id .. "Layout"))
	local World = builder("src/server/World/World" .. id)
	for seed = 1, tonumber(process.args[1]) or 8 do
		T.seed = seed * 101
		table.clear(blades)
		local world = World.build(T.place)
		local found, built, near = {}, 0, math.huge
		for _, folder in world:GetChildren() do
			for _, thing in folder:GetChildren() do
				built += 1
				for _, seller in if GROWS[folder.Name] then Layout.SELLERS else {} do
					local frame = T.CFrame.fromMatrix(seller.cframe.Position, -seller.cframe.RightVector, Vector3.yAxis, seller.cframe.LookVector)
					if (T.getPivot(thing).Position - frame.Position).Magnitude < 60 then
						local lo, hi = T.bounds(T.partsOf(thing), frame)
						if lo.X < BOOTH[2].X and hi.X > BOOTH[1].X and lo.Z < BOOTH[2].Z and hi.Z > BOOTH[1].Z and lo.Y < BOOTH[2].Y then
							table.insert(found, string.format("zone %d %s/%s", seller.zone, folder.Name, thing.Name))
						end
					end
				end
			end
		end
		for _, at in blades do
			for _, seller in Layout.SELLERS do
				near = math.min(near, ((at - seller.cframe.Position) * Vector3.new(1, 0, 1)).Magnitude)
			end
		end
		world:Destroy()
		check(#found == 0, string.format("World %d, seed %d: nothing reaches into a booth (%d things built) %s", id, seed, built, table.concat(found, ", ")))
		check(near > 12, string.format("World %d, seed %d: the nearest blades of grass are %.1f studs from the middle of a booth (%d spots with blades)", id, seed, near, #blades))
	end
end
process.exit(if failed == 0 then 0 else 1)
