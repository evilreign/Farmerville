-- Small formatting and instance helpers used across the client.
local Util = {}

-- 1234567 -> "1,234,567"
function Util.commas(n: number): string
	n = math.floor((n or 0) + 0.5)
	local negative = n < 0
	local s = tostring(math.abs(n))
	local out = s:reverse():gsub("(%d%d%d)", "%1,"):reverse()
	if out:sub(1, 1) == "," then
		out = out:sub(2)
	end
	return (negative and "-" or "") .. out
end

-- Biggest first. The XP of the late levels goes into the quintillions.
local SHORT: { { any } } = {
	{ 1e33, "Dc" },
	{ 1e30, "No" },
	{ 1e27, "Oc" },
	{ 1e24, "Sp" },
	{ 1e21, "Sx" },
	{ 1e18, "Qi" },
	{ 1e15, "Qa" },
	{ 1e12, "T" },
	{ 1e9, "B" },
	{ 1e6, "M" },
}

-- 1500 -> "1.5K", 2500000 -> "2.5M"
function Util.compact(n: number): string
	n = n or 0
	local a = math.abs(n)
	local function fmt(v: number, suffix: string): string
		local s = string.format(v >= 100 and "%.0f" or "%.1f", v)
		s = s:gsub("%.0$", "")
		return s .. suffix
	end
	for _, size in SHORT do
		if a >= size[1] then
			return fmt(n / size[1], size[2])
		end
	end
	if a >= 1e4 then
		return fmt(n / 1e3, "K")
	end
	return Util.commas(n)
end

-- "250,000", "2.5m" or "1 B" -> the whole number, or nil when it isn't one.
function Util.parseNumber(text: string): number?
	local digits, suffix = string.match(string.lower((string.gsub(text, "[%s,]", ""))), "^(%d*%.?%d*)([kmbt]?)$")
	local n = tonumber(digits)
	if not n then
		return nil
	end
	local times = ({ k = 1e3, m = 1e6, b = 1e9, t = 1e12 } :: { [string]: number })[suffix] or 1
	return if times == 1 then math.floor(n) else math.floor(n * times + 0.5)
end

-- In full up to ten million, then short: 1,234,567 but 12.3M.
function Util.short(n: number): string
	return if math.abs(n) >= 1e7 then Util.compact(n) else Util.commas(n)
end

-- seconds -> "4:05" or "1:02:03"
function Util.clock(seconds: number): string
	seconds = math.max(0, math.floor(seconds))
	local h = seconds // 3600
	local m = (seconds % 3600) // 60
	local s = seconds % 60
	if h > 0 then
		return string.format("%d:%02d:%02d", h, m, s)
	end
	return string.format("%d:%02d", m, s)
end

-- Rounds to one decimal and drops a trailing ".0".
function Util.round1(n: number): string
	local s = string.format("%.1f", n)
	return (s:gsub("%.0$", ""))
end

-- How the game shows any amount of space: "46.4 Sq Ft". One space unit is
-- 4 x 4 studs, so a foot is 4 studs (Util.feet).
function Util.sqFt(units: number): string
	return (if units >= 1000 then Util.commas(units) else Util.round1(units)) .. " Sq Ft"
end

-- How the game shows any length, height or distance: "2 Ft", from studs. Players never see studs
-- (tests/wording/check.luau).
function Util.length(studs: number): string
	return Util.round1(studs / 4) .. " Ft"
end

-- "16 x 12 Ft" from sizes in studs.
function Util.feet(width: number, depth: number): string
	return string.format("%s x %s Ft", Util.round1(width / 4), Util.round1(depth / 4))
end

-- Walks up from inst to find the nearest Model that has the attribute set,
-- stopping (exclusive) at stopAt.
function Util.ancestorWithAttribute(inst: Instance?, attribute: string, stopAt: Instance?): Model?
	local current = inst
	while current and current ~= stopAt and current ~= workspace do
		if current:IsA("Model") and current:GetAttribute(attribute) ~= nil then
			return current
		end
		current = current.Parent
	end
	return nil
end

-- 1.50 -> "1.5", 2.00 -> "2", 1.75 -> "1.75"
function Util.trimNumber(n: number, decimals: number): string
	local s = string.format("%." .. decimals .. "f", n)
	if s:find("%.") then
		s = s:gsub("0+$", ""):gsub("%.$", "")
	end
	return s
end

function Util.isAlive(inst: Instance?): boolean
	return inst ~= nil and inst.Parent ~= nil
end

return Util
