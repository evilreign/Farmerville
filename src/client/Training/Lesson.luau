--!strict
-- Pauses a race or a ride for the tutorial's tips (Tutorial/Tips.luau). Only the player's own
-- round, and only in the tutorial; for everyone else offer() does nothing.
--
--   local lesson = Lesson.new(name, session, link, root, onPause?, model?)
--   lesson.offer(id, button?) -> boolean   shows a tip that hasn't been shown and stops the round
--   dt = lesson.pass(dt)                   every frame: 0 while the round stands still
--   lesson.paused                          a tip is up, or the countdown after it runs
--
-- A paused game goes on drawing, with no time passing. The clips of the character and of
-- `model` stop where they are, and the server stops the round's clock (Link.pause).

local TrainingUI = require(script.Parent.TrainingUI)
local Link = require(script.Parent.Link)
local Session = require(script.Parent.Session)
local Tips = require(script.Parent.Parent.Tutorial.Tips)

local Lesson = {}

local COUNT, COUNT_SECONDS = 3, 0.6 -- 3, 2, 1 before it goes on

export type Lesson = {
	paused: boolean,
	offer: (id: string, button: number?) -> boolean,
	pass: (dt: number) -> number,
}

-- Stops every clip that plays on these, and returns what sets them going again.
local function freeze(models: { Instance }): () -> ()
	local speeds: { [AnimationTrack]: number } = {}
	for _, model in models do
		for _, animator in model:GetDescendants() do
			if animator:IsA("Animator") then
				for _, track in animator:GetPlayingAnimationTracks() do
					speeds[track] = track.Speed
					track:AdjustSpeed(0)
				end
			end
		end
	end
	return function()
		for track, speed in speeds do
			track:AdjustSpeed(speed)
		end
	end
end

-- first: the tip that comes before the round's own countdown, which needs no other one after it.
function Lesson.new(first: string, session: Session.Session, link: Link.Link, root: Frame, onPause: ((on: boolean) -> ())?, model: Model?): Lesson
	local self: Lesson
	local thaw: () -> () = function() end
	local left, count = 0, 0 -- of the countdown
	local early = false
	local told = false -- the server has been asked to go on
	session.maid:give(function()
		if self.paused then
			Tips.close()
			thaw()
		end
	end)

	local function goOn()
		self.paused = false
		link.clear() -- what was pressed meanwhile
		thaw()
		if onPause then
			onPause(false)
		end
	end
	-- The game goes on when the server has: never before it, or its steps would come too early.
	local function isReady(): boolean
		if not told then
			told = true
			link.pause(false)
		end
		return link.settled()
	end

	self = {
		paused = false,
		offer = function(id, button)
			if self.paused or link.refused or not Tips.wants(id) then
				return false
			end
			self.paused = true
			early, told = id == first, false
			left, count = COUNT * COUNT_SECONDS, COUNT + 1
			link.pause(true)
			if onPause then
				onPause(true)
			end
			local models: { Instance } = { session.character, session.folder }
			if model then
				table.insert(models, model)
			end
			thaw = freeze(models)
			Tips.open(id, button)
			return true
		end,
		pass = function(dt)
			if not self.paused then
				return dt
			end
			if Tips.update() then
				return 0
			end
			if early then
				if isReady() then
					goOn()
				end
				return 0
			end
			left -= dt
			local n = math.ceil(left / COUNT_SECONDS)
			if n <= 1 and isReady() and n <= 0 then
				goOn()
			elseif n < count and n > 0 then
				count = n
				TrainingUI.pop(root, tostring(n), nil, 0.34, 0.4)
			end
			return 0
		end,
	}
	return self
end

return Lesson
