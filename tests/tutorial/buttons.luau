-- Hands.luau finds the buttons of other screens by their names. This checks that those screens
-- still use them, so that renaming one there doesn't leave the tutorial without its arrow.
--   lune run tests/tutorial/buttons.luau
local fs = require("@lune/fs")

-- What has to be in each file, as it is written there.
local WRITTEN = {
	["src/client/Build/BuildUI.luau"] = { 'C.screen("FV_Build"', 'Name = "Confirm"', 'Name = "Done"', 'Name = "Slot_" .. item.id', 'id = "All"', "Name = b.text" },
	["src/client/Build/BuildMode.luau"] = { 'gui.Name = "FV_ActionBar"', 'text = "Move"', "s.lastCF = cf", "s.valid = s.refusal == nil", "s.itemId = itemId", "function BuildMode.getSession()" },
	["src/client/Build/AnimalPlacer.luau"] = { 'C.screen("FV_AnimalPlacer"', 'C.screen("FV_AnimalWarning"', 'text = "Pick another spot"', 'text = "Place"', 'text = "Cancel"', "function AnimalPlacer.aim()" },
	["src/client/UI/NamingScreen.luau"] = { 'C.screen("FV_Naming"', 'Name = "Confirm"' },
	["src/client/UI/Inventory.luau"] = { 'local WINDOW_NAME = "Inventory"', 'Name = "Tab_" .. tab.name', 'name = "Animals"', 'name = "Food & Water"' },
	["src/client/UI/ItemCard.luau"] = { 'Name = "Inv_" .. item.id', 'Name = "Place"', 'Name = "Card_" .. item.id', 'Name = "Buy"' },
	["src/client/UI/AnimalCard.luau"] = { 'Name = "Animal_" .. record.uid', 'Name = "Place"' },
	["src/client/UI/ShopWindow.luau"] = { '"Water Troughs"', '"Food Troughs"', '"Animal Feed"' },
	["src/client/UI/Components.luau"] = { 'Name = opts.Name or "Button"', 'Name = "Tab_" .. name', 'Name = "Close"' },
	["src/client/UI/WorldUI.luau"] = { 'name = "Tickets"', 'Name = "Card" .. order', 'Name = "Buy"', 'Name = "Refund"' },
	["src/client/UI/PortalMenu.luau"] = { 'name = "WorldPortal"', 'Name = "Go"', '"Travel"' },
	["src/client/UI/TradingUI.luau"] = { 'Name = "Choice" .. order', "choice(column, 3," },
	["src/client/UI/Window.luau"] = { "name = def.name", "holder = holder" },
	["src/client/Training/TrainingUI.luau"] = { 'card("TrainingSignUp"', 'card("TrainingResult"', 'Name = "Start"', 'Name = "Done"', 'Name = "Upgrade"' },
	["src/client/UI/UpgradeUI.luau"] = { "card(parent, line.id, order, count)", 'Name = "Buy"' },
	["src/client/UI/Hud.luau"] = { 'hudButton(stack, "Home"', 'hudButton(stack, "Market"', 'hudButton(stack, "Inventory"' },
}

local missing = 0
for file, words in WRITTEN do
	local source = fs.readFile(file)
	for _, word in words do
		if not string.find(source, word, 1, true) then
			missing += 1
			print("FAIL  " .. file .. " no longer has " .. word)
		end
	end
end
if missing > 0 then
	error(missing .. " missing: change src/client/Tutorial/Hands.luau too")
end
print("ok    every button the tutorial points at is there")
