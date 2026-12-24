--!strict
-- Published asset ids of the player clips: the chase and Shared.Clips (docs/CHASE.md, "Publishing").
--
-- In Studio the clips play from KeyframeSequences built at runtime
-- (Shared.Chase.ClipBuilder), so these can stay 0 while you test and edit.
-- A live game can only play uploaded animations: run EditorSetup.setup(),
-- right-click each clip in ServerStorage > RBX_ANIMSAVES > ChaseRig,
-- choose "Save to Roblox", and paste the number here. Re-publish (and update
-- the number) whenever a clip changes.
return {
	Chase_Notice = 0,
	Chase_Standoff = 0,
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
	Chase_Lasso = 0,
	Chase_Fail = 0,
	LevelUp_Strength = 0,
	LevelUp_Speed = 0,
	Train_Brace = 0,
	Train_Haul = 0,
	Train_Heave = 0,
	Train_Topple = 0,
	Train_Tired = 0,
	Train_Set = 0,
	Train_Hurdle = 0,
} :: { [string]: number }
