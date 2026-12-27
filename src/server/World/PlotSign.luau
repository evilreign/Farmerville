--!strict
-- PlotSign.luau
-- The gate at the front of every farm (Prop_PlotGate) and the carved letters on its
-- sign (Prop_SignLetters), both from assets/Props/FarmPack_PlotGate.glb, made by
-- assets/blender/plot_gate.py.
--
--   PlotSign.ready(): boolean             is the pack imported?
--   PlotSign.swap(world?): number         new gates in the place of the old ones
--   PlotSign.write(gate, lines): boolean  puts words on both sides of a new gate's sign;
--                                         false for an older gate, which has text labels
--   PlotSign.layout(lines): { Letter }    where every letter goes, without making any
--
-- Letters stand on one line and are all as tall as each other, numbers too, and what
-- is written is centred on the board by the letters themselves.
--
-- The swap works on the world as it stands, like VillageProps: a baked world needs no
-- new bake, and a gate that was moved by hand stays where it is.

local Workspace = game:GetService("Workspace")

local Shared = game:GetService("ReplicatedStorage").Shared
local Assets = require(Shared.Util.Assets)
local SignLetters = require(Shared.Config.SignLetters)

local PlotSign = {}

export type Line = { text: string, height: number, color: Color3, flourish: boolean? }
export type Letter = { part: string, color: Color3, at: Vector2, size: Vector3 }

local GATE = "Prop_PlotGate"
local LETTERS = "Prop_SignLetters"
local HALF_TURN = CFrame.Angles(0, math.pi, 0)

local WIDTH, HEIGHT = 12.3, 3.1 -- what may be written on, on a board of 13 by 3.7
local GAP = 0.36 -- between two lines
local SPACE = 0.42 -- a space, in letter heights
local NARROW = 0.68 -- a long name is squeezed this far before it gets lower too
local MIN_DEPTH = 0.12

local function widthOf(text: string): number
	local w = 0
	for ch in string.gmatch(text, ".") do
		local letter = SignLetters.LETTERS[ch]
		w += if letter then letter.w else SPACE
	end
	return w
end

function PlotSign.layout(lines: { Line }): { Letter }
	local rows, total = {}, 0
	for i, line in lines do
		local wide = widthOf(line.text)
		local height = line.height
		local squeeze = math.min(1, WIDTH / (wide * height))
		if squeeze < NARROW then
			height *= squeeze / NARROW
			squeeze = NARROW
		end
		rows[i] = { height = height, squeeze = squeeze, wide = wide * height * squeeze }
		total += height + (if i > 1 then GAP else 0)
	end
	assert(total <= HEIGHT + 0.01, "too much for the sign")
	local out: { Letter } = {}
	local y = total / 2
	for i, line in lines do
		local row = rows[i]
		y -= row.height
		local function put(ch: string, x: number)
			local letter = SignLetters.LETTERS[ch]
			table.insert(out, {
				part = letter.part,
				color = line.color,
				at = Vector2.new(x + letter.x * row.height * row.squeeze, y + letter.y * row.height),
				size = Vector3.new(letter.sx * row.height * row.squeeze, letter.sy * row.height, math.max(SignLetters.DEPTH * row.height, MIN_DEPTH)),
			})
		end
		local x = -row.wide / 2
		if line.flourish then
			local own = SignLetters.LETTERS["~"].w * row.height * row.squeeze
			put("~", x - own - 0.25)
			put("~", -x + 0.25)
		end
		for ch in string.gmatch(line.text, ".") do
			local letter = SignLetters.LETTERS[ch]
			if letter then
				put(ch, x)
			end
			x += (if letter then letter.w else SPACE) * row.height * row.squeeze
		end
		y -= GAP
	end
	return out
end

function PlotSign.ready(): boolean
	return Assets.get("Props", GATE) ~= nil and Assets.get("Props", LETTERS) ~= nil
end

-- What a size in the sign's directions is along a part's own axes, which are the
-- same ones in another order.
local function along(turned: CFrame, size: Vector3): Vector3
	local own = turned:VectorToObjectSpace(size)
	return Vector3.new(math.abs(own.X), math.abs(own.Y), math.abs(own.Z))
end

function PlotSign.write(gate: Model, lines: { Line }): boolean
	local board = gate:FindFirstChild("PlotSign", true)
	local kit = Assets.get("Props", LETTERS)
	if gate:GetAttribute("AssetName") ~= GATE or not (board and board:IsA("BasePart") and kit and kit:IsA("Model")) then
		return false
	end
	local old = gate:FindFirstChild("Lettering")
	if old then
		old:Destroy()
	end
	local lettering = Instance.new("Folder")
	lettering.Name = "Lettering"
	local middle = CFrame.new(board.CFrame.Position) * gate:GetPivot().Rotation
	local face = along(middle:ToObjectSpace(board.CFrame):Inverse(), board.Size).Z / 2
	local upright = kit:GetPivot()
	for _, letter in PlotSign.layout(lines) do
		local template = kit:FindFirstChild(letter.part)
		if not (template and template:IsA("BasePart")) then
			continue
		end
		local turned = upright:ToObjectSpace(template.CFrame).Rotation
		for _, side in { middle, middle * HALF_TURN } do
			local p = template:Clone()
			p.Anchored = true
			p.CanCollide = false
			p.CanTouch = false
			p.CanQuery = false
			p.CastShadow = false
			p.Material = Enum.Material.SmoothPlastic
			p.Color = letter.color
			p.Size = along(turned, letter.size)
			p.CFrame = side * CFrame.new(letter.at.X, letter.at.Y, face + letter.size.Z / 2) * turned
			p.Parent = lettering
		end
	end
	lettering.Parent = gate
	return true
end

-- A new gate standing on cf, which looks away from the farm.
function PlotSign.spawn(cf: CFrame, plotId: number, parent: Instance?): Model
	local gate = Assets.spawn(Assets.get("Props", GATE) :: Instance, cf * HALF_TURN, 1, parent)
	gate.Name = "PlotGate_" .. plotId
	gate:SetAttribute("PlotId", plotId)
	local board = gate:FindFirstChild("Sign", true)
	if board then
		board.Name = "PlotSign"
	end
	for _, d in gate:GetDescendants() do
		if d:IsA("BasePart") then
			d:SetAttribute("FV_Styled", true) -- painted already
		end
	end
	PlotSign.write(gate, PlotSign.plot(plotId))
	return gate
end

local INK = Color3.fromRGB(92, 44, 24)
local ACCENT = Color3.fromRGB(168, 52, 34)

function PlotSign.plot(plotId: number): { Line }
	return { { text = "PLOT " .. plotId, height = 2.4, color = INK } }
end

function PlotSign.farm(owner: string): { Line }
	return { { text = string.upper(owner) .. "'S", height = 1.65, color = INK }, { text = "FARM", height = 1.05, color = ACCENT, flourish = true } }
end

-- Returns how many gates it swapped.
function PlotSign.swap(world: Instance?): number
	local root = world or Workspace:FindFirstChild("World")
	local village = root and root:FindFirstChild("Village")
	local gates = village and village:FindFirstChild("Gates")
	if not (gates and PlotSign.ready()) then
		return 0
	end
	local count = 0
	for _, old in gates:GetChildren() do
		local id = tonumber(string.match(old.Name, "^PlotGate_(%d+)$"))
		if id and old:IsA("Model") and old:GetAttribute("AssetName") ~= GATE then
			local pivot = old:GetPivot()
			local box, size = old:GetBoundingBox()
			local ground = box.Position.Y - size.Y / 2
			PlotSign.spawn(CFrame.new(pivot.X, ground, pivot.Z) * pivot.Rotation, id, gates)
			old:Destroy()
			count += 1
		end
	end
	if count > 0 then
		print(string.format("[Farmerville] New gates for %d farms", count))
	end
	return count
end

return PlotSign
