--!strict
-- Where a cinematic for the training minigames goes. There are none yet: both
-- moments below return at once.
--
-- The Controller calls play() and waits for it to return:
--   "intro"  the round is agreed, before the 3-2-1 countdown
--   "outro"  the round is over, before the result card
--
-- To add one, set Cutscenes.handlers.strength.intro (and so on) to a function
-- that moves the camera and yields until it is done. The player's controls are
-- already off and the camera is already Scriptable; afterwards the minigame
-- takes the camera back by itself. An intro longer than a few seconds also
-- needs Config.LATE_SLACK raised by as much, because the server times rounds.

local Cutscenes = {}

export type Scene = {
	kind: "strength" | "speed",
	character: Model,
	root: BasePart,
	humanoid: Humanoid,
	camera: Camera,
	station: number,
	tier: number,
	won: boolean?, -- outro only
}
export type Handler = (scene: Scene) -> ()

Cutscenes.handlers = { strength = {}, speed = {} } :: { [string]: { [string]: Handler } }

function Cutscenes.play(moment: "intro" | "outro", scene: Scene)
	local handler = Cutscenes.handlers[scene.kind][moment]
	if handler then
		local ok, err = pcall(handler, scene)
		if not ok then
			warn("[Farmerville] Training cutscene failed:", err)
		end
	end
end

return Cutscenes
