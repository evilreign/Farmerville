--!strict
-- Lets players sit on the benches of the map: two on each, with the sign and the rules of SwingService.
-- The Park Bench that players put on their farms has a seat of its own (Models/Items/Decor/Leisure.luau).
--
--   BenchService.start()                 once the world stands. Benches that come, go or move later are followed
--   BenchService.places(bench)           -> where people sit on it: the middle of each seat, looking forward
--
-- The seats are only made while the game runs, and kept outside of Workspace.World: a prompt or a tag inside a
-- bench would make it a thing that can't be moved (MapThings.isNeeded), and LiveMap copies what it moves.

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Workspace = game:GetService("Workspace")

local Shared = ReplicatedStorage.Shared
local MapThings = require(Shared.MapThings)
local Sitting = require(Shared.Util.Sitting)
local SwingService = require(script.Parent.SwingService)

local BenchService = {}

local MODEL = "Prop_Bench" -- assets/Props, made by P_bench in assets/blender/market.py
local NAMES = { Bench = true, [MODEL] = true }
local SEAT = Vector3.new(2, 0.2, 1.2) -- studs that somebody sits on; it isn't seen
local APART = 2.3 -- studs between the two, on a bench of the normal length
local LENGTH = 5.6 -- studs, that bench
local BOARD = 0.085 -- its part Seat is the boards and the back: the boards end this far up in it
local BUILT_TOP = 1.68 -- studs, the boards of a bench built from parts (World/Village.luau, World/Market.luau)

local seats: { [Instance]: Folder } = {}
local home: Folder? = nil

local function isBench(inst: Instance): boolean
	return inst:IsA("Model") and (NAMES[inst.Name] == true or inst:GetAttribute("AssetName") == MODEL)
end

-- The top of the boards in the middle of the bench, looking forward, and its length. Read from its own two parts,
-- so that it doesn't matter which way the model was turned when it was imported.
local function top(bench: Model): (CFrame, number)
	local boards, frame = bench:FindFirstChild("Seat", true), bench:FindFirstChild("Frame", true)
	if boards and frame and boards:IsA("BasePart") and frame:IsA("BasePart") then
		local cf, size = boards.CFrame, boards.Size
		local axes = { { cf.RightVector, size.X }, { cf.UpVector, size.Y }, { cf.LookVector, size.Z } } :: { { any } }
		local up = bench:GetPivot().UpVector
		table.sort(axes, function(a, b)
			return math.abs(a[1]:Dot(up)) > math.abs(b[1]:Dot(up))
		end)
		local high, long, deep = axes[1], axes[2], axes[3]
		if long[2] < deep[2] then
			long, deep = deep, long
		end
		up = if high[1]:Dot(up) < 0 then -high[1] else high[1]
		-- The boards reach further out in front than the back does behind: their middle is in front of the frame's.
		local back = if (cf.Position - frame.CFrame.Position):Dot(deep[1]) > 0 then -deep[1] else deep[1]
		return CFrame.fromMatrix(cf.Position + up * high[2] * (BOARD - 0.5), back:Cross(-up), up, back), long[2]
	end
	local base = bench:GetPivot()
	if bench:GetAttribute("AssetName") then
		base *= CFrame.Angles(0, math.pi, 0) -- imported ones have their front at +Z
	end
	return base * CFrame.new(0, BUILT_TOP, 0), LENGTH
end

function BenchService.places(bench: Model): { CFrame }
	local middle, length = top(bench)
	local aside = APART / 2 * length / LENGTH
	return {
		middle * CFrame.new(-aside, -SEAT.Y / 2, 0),
		middle * CFrame.new(aside, -SEAT.Y / 2, 0),
	}
end

local function add(inst: Instance)
	if seats[inst] or not isBench(inst) or not inst:IsDescendantOf(Workspace) then
		return
	end
	local folder = Instance.new("Folder")
	folder.Name = "Bench"
	seats[inst] = folder
	for _, at in BenchService.places(inst :: Model) do
		local seat = Instance.new("Seat")
		seat.Name = "BenchSeat"
		seat.Size = SEAT
		seat.CFrame = at
		seat.Transparency = 1
		seat.Anchored = true
		-- Nobody is caught by walking into it, and a click goes to the bench.
		seat.CanCollide, seat.CanQuery, seat.CanTouch, seat.CastShadow = false, false, false, false
		seat.Parent = folder
		SwingService.offer(seat, seat, "Bench")
	end
	folder.Parent = home
end

local function remove(inst: Instance)
	local folder = seats[inst]
	if folder then
		seats[inst] = nil
		Sitting.clear(folder)
		folder:Destroy()
	end
end

function BenchService.start()
	local world = Workspace:FindFirstChild(MapThings.WORLD)
	if home or not world then
		return
	end
	local folder = Instance.new("Folder")
	folder.Name = "BenchSeats"
	folder.Parent = Workspace
	home = folder
	world.DescendantAdded:Connect(add)
	world.DescendantRemoving:Connect(remove)
	for _, inst in world:GetDescendants() do
		add(inst)
	end
end

return BenchService
