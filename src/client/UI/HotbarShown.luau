-- Whether the numbered bar (Hotbar.luau) is on the screen. Apart from it, so that what
-- needs the bar's place can hide it without knowing the rest of it.
--   HotbarShown.get() / HotbarShown.set(on)
--   HotbarShown.HEIGHT    pixels at the bottom of the screen that it takes, whatever our own scale is
--   HotbarShown.Changed
local Signal = require(script.Parent.Parent.Signal)

local HotbarShown = {}

HotbarShown.HEIGHT = 74
HotbarShown.Changed = Signal.new()

local shown = true

function HotbarShown.get(): boolean
	return shown
end

function HotbarShown.set(on: boolean)
	if on ~= shown then
		shown = on
		HotbarShown.Changed:Fire(on)
	end
end

return HotbarShown
