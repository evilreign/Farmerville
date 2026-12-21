--!strict
-- Published asset ids of the player chase clips (docs/CHASE.md, "Publishing").
--
-- In Studio the clips play straight from the KeyframeSequences in
-- Shared.Chase.Animations, so these can stay 0 while you test and edit.
-- A live game can only play uploaded animations: right-click each
-- KeyframeSequence in ReplicatedStorage > Shared > Chase > Animations,
-- choose "Save to Roblox", and paste the number here. Re-publish (and update
-- the number) whenever a clip changes.
return {
	Chase_Notice = 0,
	Chase_Launch = 0,
	Chase_Sprint = 0,
	Chase_Sprint_B = 0,
	Chase_Boost = 0,
	Chase_Dash = 0,
	Chase_Stumble = 0,
	Chase_Dive = 0,
	Chase_Leap = 0,
	Chase_Hold = 0,
	Chase_Tug = 0,
	Chase_Victory = 0,
	Chase_Victory_B = 0,
	Chase_Fail = 0,
} :: { [string]: number }
