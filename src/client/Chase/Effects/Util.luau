--!strict
-- Small helpers shared by the chase cinematic and its effects: springs,
-- easing, a task list for timed animations (scaled or real time) and a
-- cleanup bag. Everything here is plain data + functions so strict mode stays
-- happy without metatables.

local Util = {}

-- Easing ---------------------------------------------------------------------

function Util.clamp01(x: number): number
	return if x < 0 then 0 elseif x > 1 then 1 else x
end

function Util.smoothstep(x: number): number
	x = Util.clamp01(x)
	return x * x * (3 - 2 * x)
end

function Util.smootherstep(x: number): number
	x = Util.clamp01(x)
	return x * x * x * (x * (x * 6 - 15) + 10)
end

function Util.easeOutCubic(x: number): number
	x = Util.clamp01(x)
	local i = 1 - x
	return 1 - i * i * i
end

function Util.easeOutExpo(x: number): number
	x = Util.clamp01(x)
	return if x >= 1 then 1 else 1 - 2 ^ (-10 * x)
end

function Util.lerp(a: number, b: number, t: number): number
	return a + (b - a) * t
end

-- Frame-rate independent exponential approach: covers ~63% of the way to b
-- every 1/rate seconds.
function Util.damp(a: number, b: number, rate: number, dt: number): number
	return a + (b - a) * (1 - math.exp(-rate * dt))
end

function Util.dampV(a: Vector3, b: Vector3, rate: number, dt: number): Vector3
	return a:Lerp(b, 1 - math.exp(-rate * dt))
end

function Util.lerpColor(a: Color3, b: Color3, t: number): Color3
	return a:Lerp(b, Util.clamp01(t))
end

-- Horizontal unit vector (fallback if the input is (near) vertical / zero).
function Util.flat(v: Vector3, fallback: Vector3?): Vector3
	local f = Vector3.new(v.X, 0, v.Z)
	if f.Magnitude < 1e-4 then
		return fallback or Vector3.new(0, 0, -1)
	end
	return f.Unit
end

-- Distance at which a span of `span` studs fills the screen width.
function Util.frameDistance(span: number, fovDeg: number, aspect: number): number
	local halfTan = math.tan(math.rad(fovDeg) * 0.5) * math.max(aspect, 0.5)
	return (span * 0.5) / math.max(halfTan, 0.05)
end

-- Springs ----------------------------------------------------------------------
-- Damped harmonic springs. damp = 1 is critically damped (no overshoot);
-- below 1 rings (used for FOV punches and camera kicks).

export type Spring = { value: number, velocity: number, target: number, freq: number, damp: number }

function Util.spring(value: number, freq: number, damp: number): Spring
	return { value = value, velocity = 0, target = value, freq = freq, damp = damp }
end

function Util.stepSpring(s: Spring, dt: number): number
	local steps = math.max(1, math.ceil(dt / (1 / 240)))
	local h = dt / steps
	local w = s.freq * math.pi * 2
	for _ = 1, steps do
		local acc = w * w * (s.target - s.value) - 2 * s.damp * w * s.velocity
		s.velocity += acc * h
		s.value += s.velocity * h
	end
	return s.value
end

function Util.impulse(s: Spring, velocity: number)
	s.velocity += velocity
end

-- Kicks a spring resting at its target so its first overshoot peaks at about
-- `peak` (in the spring's units), whatever its frequency and damping.
function Util.kick(s: Spring, peak: number)
	local z = math.clamp(s.damp, 0.01, 0.99)
	local w = s.freq * math.pi * 2
	local wd = math.sqrt(1 - z * z)
	local f = math.exp(-z / wd * math.atan2(wd, z))
	s.velocity += peak * w / f
end

-- Tasks ------------------------------------------------------------------------
-- A tiny animation runner. Each task calls step(alpha 0..1) every frame for
-- `duration` seconds (scaled by the chase time scale if `scaled`), then done().
-- Cleared on destroy, so nothing outlives the cinematic.

export type Task = {
	t: number,
	duration: number,
	scaled: boolean,
	step: (alpha: number) -> (),
	done: (() -> ())?,
}
export type Tasks = { list: { Task } }

function Util.tasks(): Tasks
	return { list = {} }
end

function Util.addTask(tasks: Tasks, duration: number, scaled: boolean, step: (alpha: number) -> (), done: (() -> ())?)
	local task: Task = { t = 0, duration = math.max(duration, 1e-3), scaled = scaled, step = step, done = done }
	table.insert(tasks.list, task)
	step(0)
end

function Util.stepTasks(tasks: Tasks, dt: number, timeScale: number)
	local list = tasks.list
	local i = 1
	while i <= #list do
		local task = list[i]
		task.t += if task.scaled then dt * timeScale else dt
		local a = math.min(task.t / task.duration, 1)
		local ok, err = pcall(task.step, a)
		if not ok then
			warn("[Farmerville] chase fx task: " .. tostring(err))
			a = 1
		end
		if a >= 1 then
			table.remove(list, i)
			if task.done then
				pcall(task.done)
			end
		else
			i += 1
		end
	end
end

-- Finishes every task right away (done() still runs so instances get cleaned).
function Util.clearTasks(tasks: Tasks)
	local list = tasks.list
	tasks.list = {}
	for _, task in list do
		if task.done then
			pcall(task.done)
		end
	end
end

-- Delayed calls in real time ----------------------------------------------------

export type Timer = { left: number, fn: () -> () }
export type Timers = { list: { Timer } }

function Util.timers(): Timers
	return { list = {} }
end

function Util.after(timers: Timers, seconds: number, fn: () -> ())
	table.insert(timers.list, { left = seconds, fn = fn })
end

function Util.stepTimers(timers: Timers, dt: number)
	local list = timers.list
	local i = 1
	while i <= #list do
		local timer = list[i]
		timer.left -= dt
		if timer.left <= 0 then
			table.remove(list, i)
			local ok, err = pcall(timer.fn)
			if not ok then
				warn("[Farmerville] chase timer: " .. tostring(err))
			end
		else
			i += 1
		end
	end
end

-- Cleanup bag -------------------------------------------------------------------

export type Bag = { items: { Instance | RBXScriptConnection } }

function Util.bag(): Bag
	return { items = {} }
end

function Util.give<T>(bag: Bag, item: T): T
	table.insert(bag.items, item :: any)
	return item
end

function Util.clean(bag: Bag)
	local items = bag.items
	bag.items = {}
	for i = #items, 1, -1 do
		local item = items[i]
		if typeof(item) == "RBXScriptConnection" then
			item:Disconnect()
		elseif typeof(item) == "Instance" then
			pcall(function()
				item:Destroy()
			end)
		end
	end
end

-- Sequences ---------------------------------------------------------------------

function Util.numSeq(points: { { number } }): NumberSequence
	local keys = {}
	for _, p in points do
		table.insert(keys, NumberSequenceKeypoint.new(p[1], p[2], p[3] or 0))
	end
	return NumberSequence.new(keys)
end

function Util.colorSeq(a: Color3, b: Color3?): ColorSequence
	return ColorSequence.new(a, b or a)
end

return Util
