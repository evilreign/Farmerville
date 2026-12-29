--!strict
-- How much a bull ride moves on this player's screen: the camera, and the bulls themselves.
-- Every amount is here, so that one switch turns it all down for who gets motion sick.
--
--   Motion.now() -> Amounts   read every frame, so a change shows at once
--   Motion.set(off)           "Reduce motion" in the settings menu: true turns the motion off
--   Motion.isOff() -> boolean for the race, which only has a calmer start
--
-- Who turned on Reduced Motion on their device has it off anyway.

local GuiService = game:GetService("GuiService")

local Motion = {}

export type Amounts = {
	knock: number, -- how hard a buck, a miss or a fall jolts the camera
	drift: number, -- how far the camera swings round the bull's face by itself
	tilt: number, -- how far it leans as you slip down the side
	bull: number, -- weight of the bucking clips: 1 is as they were animated
	spin: boolean, -- the bull turns right round after each step
}

local NORMAL: Amounts = { knock = 0.45, drift = 0.45, tilt = 0.6, bull = 0.65, spin = true }
local OFF: Amounts = { knock = 0, drift = 0, tilt = 0, bull = 0.2, spin = false } -- the bull still shows which way it bucks

local off = false

function Motion.set(turnedOff: boolean)
	off = turnedOff
end

function Motion.isOff(): boolean
	return off or GuiService.ReducedMotionEnabled
end

function Motion.now(): Amounts
	return if Motion.isOff() then OFF else NORMAL
end

return Motion
