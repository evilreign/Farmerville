--!strict
-- The delivery truck beside the order board (docs/ORDERS.md): its road, its times and where the boxes go.
--
--   OrderTruck.pose(phase, elapsed)   where it is `elapsed` seconds into "leaving" or "coming"
--   OrderTruck.LEAVING, .COMING       how long those take, tailgate included
--   OrderTruck.slot(i)                the i-th box's place in the bed
--   OrderTruck.heap(i)                where a box waits on the grass while the truck is away
--
-- All of it is on flat ground; client/OrderTruck.luau lifts it onto the terrain. Front at LookVector.
-- FLOOR, the rows and the box size are those of assets/blender/order_truck.py.

local OrderTruck = {}

OrderTruck.WAIT = 30 -- seconds after the last box before it drives off
OrderTruck.AWAY = 20 -- seconds it stays away
OrderTruck.AWAY_WANTED = 3 -- the same when boxes are waiting for it
OrderTruck.THROW_GAP = 0.22 -- seconds between two boxes
OrderTruck.FLIGHT = 0.75 -- seconds a box is in the air
OrderTruck.FULL_PAUSE = 2 -- seconds a full truck stands before it goes

OrderTruck.SIZE = Vector3.new(6.4, 7, 14.4)
OrderTruck.WHEEL_TURN = 2 * math.pi * 1.18 -- studs a wheel rolls in one turn
OrderTruck.AXLE = 4.2 -- studs from the middle to either axle

-------------------------------------------------------------------------------
-- The boxes
-------------------------------------------------------------------------------
local FLOOR, BOX_HIGH = 2.73, 1.32
local COLUMNS = { -1.74, 0, 1.74 }
local ROWS = { 2.0, 3.88, 5.76 } -- from the cab to the tailgate
local LAYERS = 2
OrderTruck.CAPACITY = #COLUMNS * #ROWS * LAYERS

-- In the truck's own space, on the bottom of the box. Every other one is turned round, so they don't look stamped.
function OrderTruck.slot(i: number): CFrame
	local n = i - 1
	local layer = n // (#COLUMNS * #ROWS)
	local row = n // #COLUMNS % #ROWS + 1
	return CFrame.new(COLUMNS[n % #COLUMNS + 1], FLOOR + layer * BOX_HIGH, ROWS[row]) * CFrame.Angles(0, math.pi * (n % 2), 0)
end

-- Which of the three boxes. The open one has things sticking out, so it is only for the top.
function OrderTruck.look(i: number): string
	local n = i - 1
	if n >= OrderTruck.CAPACITY / 2 and n % 5 == 1 then
		return "order_box_c"
	end
	return if (n + n // 3) % 2 == 0 then "order_box_a" else "order_box_b"
end

-------------------------------------------------------------------------------
-- The road, in its own space: it starts in the middle of the parked truck and runs straight along +Z. HOME puts
-- it in the world, between the stall and the leftmost leaderboard, a little turned: south past the
-- birch behind them. The truck stands with its tailgate to the players, drives straight out, and on its way back
-- turns west and backs in. tests/order_truck has what stands along it.
-------------------------------------------------------------------------------
local HOME = CFrame.new(-19.5, 0, 108) * CFrame.Angles(0, math.rad(-10), 0)
OrderTruck.PARK = HOME * CFrame.Angles(0, math.pi, 0)
local FAR = 137 -- where it is out of sight
local TURN = 13 -- radius of both bends
local BEND = 36 -- where the bend it backs out of ends: past the birch and the rocks
local FADE = 26 -- studs over which it fades

OrderTruck.HEAP = HOME * CFrame.new(-5.6, 0, -1.5)
OrderTruck.HEAP_MOST = 8
function OrderTruck.heap(i: number): CFrame
	local n = i - 1
	local spot = CFrame.new((n % 2) * 1.8 - 0.9, n // 4 * BOX_HIGH, n // 2 % 2 * 2 - 1)
	return OrderTruck.HEAP * spot * CFrame.Angles(0, 0.12 * ((n * 2) % 3 - 1), 0)
end

-- Seconds and studs of a drive that speeds up, holds its speed and brakes.
type Drive = { length: number, top: number, up: number, down: number }
local OUT: Drive = { length = FAR, top = 27, up = 9, down = 1e6 }
local IN_LANE = FAR - (BEND + 2 * TURN)
local IN: Drive = { length = IN_LANE + TURN * math.pi / 2, top = 23, up = 1e6, down = 8 }
local BACK: Drive = { length = TURN * math.pi / 2 + BEND, top = 9, up = 6, down = 5 }

local function seconds(d: Drive): number
	local speeding, braking = d.top / d.up, d.top / d.down
	local rest = d.length - d.top * (speeding + braking) / 2
	assert(rest >= 0, "the truck has no room to reach its speed")
	return speeding + rest / d.top + braking
end

-- How far it is after t seconds, and how fast it goes.
local function driven(d: Drive, t: number): (number, number)
	local total = seconds(d)
	if t <= 0 then
		return 0, 0
	elseif t >= total then
		return d.length, 0
	elseif t < d.top / d.up then
		return d.up * t * t / 2, d.up * t
	elseif t > total - d.top / d.down then
		local left = total - t
		return d.length - d.down * left * left / 2, d.down * left
	end
	return d.top * d.top / d.up / 2 + (t - d.top / d.up) * d.top, d.top
end

OrderTruck.SHUT = 1.1 -- the tailgate goes up before it drives off
OrderTruck.TURN_ROUND = 0.6 -- it stands still before it backs up
OrderTruck.DROP = 1.1 -- and the tailgate comes down when it is back
OrderTruck.LEAVING = OrderTruck.SHUT + seconds(OUT)
OrderTruck.BACKING = seconds(IN) + OrderTruck.TURN_ROUND -- when it starts to back up
OrderTruck.BACK = OrderTruck.BACKING + seconds(BACK) -- when it stands in its place again
OrderTruck.COMING = OrderTruck.BACK + OrderTruck.DROP

-- frame: on flat ground. speed: studs a second, less than 0 when it backs up. steer: -1 right to 1 left.
-- fade: 0 is solid, 1 is gone.
export type Pose = { frame: CFrame, speed: number, steer: number, fade: number }

local function heading(x: number, z: number, yaw: number): CFrame
	return HOME * CFrame.new(x, 0, z) * CFrame.Angles(0, yaw, 0)
end

function OrderTruck.pose(phase: string, elapsed: number): Pose
	if phase == "leaving" then
		local s, v = driven(OUT, elapsed - OrderTruck.SHUT)
		return { frame = heading(0, s, math.pi), speed = v, steer = 0, fade = math.clamp((s - (OUT.length - FADE)) / FADE, 0, 1) }
	elseif phase == "coming" and elapsed < OrderTruck.BACKING then
		-- back up the lane, then a bend to the left until it looks west
		local s, v = driven(IN, elapsed)
		local bend = math.max(0, s - IN_LANE) / TURN
		local z = FAR - math.min(s, IN_LANE)
		local still = math.clamp((elapsed - seconds(IN)) / OrderTruck.TURN_ROUND, 0, 1) -- the wheels swing to the other side
		return {
			frame = heading(-TURN * (1 - math.cos(bend)), z - TURN * math.sin(bend), bend),
			speed = v,
			steer = math.clamp((s - IN_LANE + 5) / 8, 0, 1) - 2 * still,
			fade = math.clamp(1 - s / FADE, 0, 1),
		}
	elseif phase == "coming" then
		-- backwards round the other bend, until it looks south again
		local s, v = driven(BACK, elapsed - OrderTruck.BACKING)
		local bend = math.min(s / TURN, math.pi / 2)
		local back = math.max(0, s - TURN * math.pi / 2)
		return {
			frame = heading(-TURN * (1 - math.sin(bend)), BEND + TURN * math.cos(bend) - back, math.pi / 2 + bend),
			speed = -v,
			steer = -math.clamp((TURN * math.pi / 2 + 3 - s) / 6, 0, 1),
			fade = 0,
		}
	end
	return { frame = OrderTruck.PARK, speed = 0, steer = 0, fade = if phase == "gone" then 1 else 0 }
end

-------------------------------------------------------------------------------
-- What it does when. Everyone has a truck of their own, that fills with their own orders.
--
--   local trips = OrderTruck.trips(now)
--   trips.order(count, now)     the player filled orders
--   trips.step(now)             call often. Returns what happens now: "load" (a box flies into trips.sent's
--                               slot), "leave", "gone", "come" or "park"; nil when nothing does
-------------------------------------------------------------------------------
export type Trips = {
	phase: string, -- "parked", "leaving", "gone" or "coming"
	since: number, -- when that began
	waiting: number, -- boxes that aren't on their way into the truck yet
	sent: number, -- boxes in it, and on their way in
	order: (count: number, now: number) -> (),
	step: (now: number) -> string?,
}

function OrderTruck.trips(start: number): Trips
	local trips = { phase = "parked", since = start, waiting = 0, sent = 0 } :: any
	local last, nextThrow = start, start

	local function enter(phase: string, now: number)
		trips.phase, trips.since = phase, now
	end

	function trips.order(count: number, now: number)
		trips.waiting += count
		last = math.max(last, now)
	end

	function trips.step(now: number): string?
		local elapsed = now - trips.since
		if trips.phase == "parked" then
			local full = trips.sent >= OrderTruck.CAPACITY
			if trips.waiting > 0 and not full then
				if now < nextThrow then
					return nil
				end
				trips.waiting -= 1
				trips.sent += 1
				nextThrow = now + OrderTruck.THROW_GAP
				last = math.max(last, now)
				return "load"
			end
			if trips.sent > 0 and now - last >= (if full then OrderTruck.FLIGHT + OrderTruck.FULL_PAUSE else OrderTruck.WAIT) then
				enter("leaving", now)
				return "leave"
			end
		elseif trips.phase == "leaving" and elapsed >= OrderTruck.LEAVING then
			trips.sent = 0
			enter("gone", now)
			return "gone"
		elseif trips.phase == "gone" and elapsed >= (if trips.waiting > 0 then OrderTruck.AWAY_WANTED else OrderTruck.AWAY) then
			enter("coming", now)
			return "come"
		elseif trips.phase == "coming" and elapsed >= OrderTruck.COMING then
			enter("parked", now)
			return "park"
		end
		return nil
	end

	return trips
end

return OrderTruck
