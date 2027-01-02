--!strict
-- The fountain in the middle of the market, made in Blender (assets/blender/fountain.py). Its water moves on the clients
-- (src/client/Fountain.luau).
--   Fountain.place(folder)   puts it up in the market's Decor folder, in the place of the one that stands there
--   Fountain.ensure()        server start: does that in a world that was baked with the old one, so no new bake is needed,
--                            and takes away the loose stones that older bakes laid round it
-- Until Props/Market_Fountain_Grand is imported the old stone fountain stands here, with still water.
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Workspace = game:GetService("Workspace")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local Assets = require(Shared.Util.Assets)
local Build = require(Shared.Util.Build)
local WorldLayout = require(Shared.Config.WorldLayout)

local Fountain = {}

Fountain.TAG = "FV_Fountain" -- the clients look for it
local NAME = "Fountain"
local CENTRE = WorldLayout.MARKET_CENTER + Vector3.new(0, WorldLayout.GROUND_Y + 0.15, 0) -- on the brick floor
local rgb = Color3.fromRGB

-- Simple shapes to bump into (you can climb in and wade), clear water, and lights that come on at night.
local function finish(f: Model)
	for _, d in f:GetDescendants() do
		if d:IsA("BasePart") then
			d.CanCollide = false
			if string.find(d.Name, "Gold", 1, true) or d.Name == "Mosaic" or d.Name == "Rocks" then
				d.CastShadow = d.Name == "GoldStatues"
			end
			if d.Name == "LampGlass" then
				d.Material, d.Color, d.CastShadow = Enum.Material.Neon, rgb(255, 226, 170), false
				d:SetAttribute("FV_Styled", true)
			elseif d.Name == "Water" then
				local look = d:FindFirstChildOfClass("SurfaceAppearance")
				if look then
					look:Destroy()
				end
				-- clear enough for the mosaic to show through
				d.Material, d.Color, d.Transparency, d.Reflectance = Enum.Material.Glass, rgb(150, 214, 220), 0.5, 0.04
				d.CastShadow = false
				d:SetAttribute("FV_Styled", true)
			end
		end
	end
	local at = CFrame.new(CENTRE)
	local function wall(props: { [string]: any })
		props.Name, props.Transparency, props.CastShadow, props.CanQuery, props.Parent = "Wall", 1, false, false, f
		if props.Size then
			Build.part(props)
		else
			Build.cylinder(props)
		end
	end
	for _, c in { { 23.6, 0.36 }, { 22.8, 0.7 }, { 21, 1.15 }, { 7, 5.6 }, { 3, 9.2 }, { 1.8, 13 } } do -- steps, floor, drum, columns
		wall({ Height = c[2], Diameter = c[1], CFrame = at * CFrame.new(0, c[2] / 2, 0) })
	end
	for i = 0, 23 do -- the basin's wall
		wall({ Size = Vector3.new(2.95, 3, 1.1), CFrame = at * CFrame.Angles(0, i * math.pi / 12, 0) * CFrame.new(0, 1.5, 10.85) })
	end
	local function light(pos: Vector3, color: Color3, range: number, night: number, day: number)
		local spot = Instance.new("Attachment")
		spot.Name = "Light"
		local host = f:FindFirstChild("Basin", true) :: BasePart
		spot.CFrame = host.CFrame:ToObjectSpace(at * CFrame.new(pos))
		spot.Parent = host
		local l = Instance.new("PointLight")
		l.Color, l.Range, l.Brightness, l.Shadows = color, range, day, false
		l:SetAttribute("NightBrightness", night)
		l:AddTag("NightLight")
		l.Parent = spot
	end
	for i = 0, 3 do
		-- the lanterns stand on every other pier; the lights under water shine between the horses
		local lamp_, pool = (67.5 + 90 * i) / 180 * math.pi, i * math.pi / 2
		light(Vector3.new(math.cos(lamp_) * 10.6, 4.8, -math.sin(lamp_) * 10.6), rgb(255, 206, 136), 16, 0.6, 0)
		light(Vector3.new(math.cos(pool) * 6.8, 2, -math.sin(pool) * 6.8), rgb(110, 226, 255), 14, 0.8, 0)
	end
	light(Vector3.new(0, 10.8, 0), rgb(140, 232, 255), 14, 0.6, 0)
	light(Vector3.new(0, 15.4, 3), rgb(255, 214, 140), 12, 0.7, 0)
end

function Fountain.place(folder: Instance)
	local grand = Assets.get("Props", "Market_Fountain_Grand")
	local template = grand or Assets.get("Props", "Market_Fountain_Stone")
	if not grand then
		warn("[Farmerville] Market_Fountain_Grand isn't imported: import assets/Props/Market_Fountain_Grand.glb (docs/ASSETS.md).")
	end
	local old = folder:FindFirstChild(NAME)
	if not template or (old and not grand) then
		return
	end
	if old then
		old:Destroy()
	end
	local f = Assets.spawn(template, CFrame.new(CENTRE), 1, folder) -- its front faces the entrance (+Z) as it is
	f.Name = NAME
	if grand then
		finish(f)
		f:AddTag(Fountain.TAG)
	end
end

function Fountain.ensure()
	local world = Workspace:FindFirstChild("World") or Workspace
	local market = world:FindFirstChild("Market")
	local paving = market and market:FindFirstChild("Paving")
	for _, d in if paving then paving:GetChildren() else {} do
		if d.Name == "Flagstone" then
			d:Destroy()
		end
	end
	local decor = market and market:FindFirstChild("Decor")
	if decor and not (decor:FindFirstChild(NAME) :: any or decor):FindFirstChild("Mosaic", true) then
		Fountain.place(decor)
	end
end

return Fountain
