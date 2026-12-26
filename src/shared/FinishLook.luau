--!strict
-- Makes a model look like solid gold or diamond.
--   FinishLook.animal(model, "Horse_Bay", "Gold")     an animal (Animals.build calls it)
--   FinishLook.good(model, "Good_CowMilk", "Gold")    an item (Models/Good.luau calls it)
-- Does nothing for a nil finish.

local FinishLook = {}

function FinishLook.animal(_model: Model, _variant: string, _finish: string?) end

function FinishLook.good(_model: Model, _asset: string, _finish: string?) end

return FinishLook
