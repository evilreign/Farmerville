--!strict
-- The sign that says how lucky a find is: its rarity, size class and finish, the odds of
-- meeting one like it (Shared/WildOdds.luau), and what those are the odds of. It hangs inside the black bar over the
-- standoff's close-ups, so it covers neither face, nor the LEAVE button at the bottom.
--   OddsSign.new(root, find, rng) -> { holder, scale }    find: { variant, size, finish? }
--   OddsSign.fit(sign, screenHeight)   root's height in virtual px; again when it changes
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage:WaitForChild("Shared")
local AnimalInfo = require(Shared:WaitForChild("AnimalInfo"))
local Feed = require(Shared:WaitForChild("Config"):WaitForChild("Feed"))
local Finishes = require(Shared:WaitForChild("Config"):WaitForChild("Finishes"))
local WildOdds = require(Shared:WaitForChild("WildOdds"))
local UI = script.Parent.Parent.Parent.UI
local AnimalCard = require(UI.AnimalCard)
local C = require(UI.Components)
local Theme = require(UI.Theme)
local Western = require(script.Parent.Western)

local OddsSign = {}

export type Find = { variant: string, size: number, finish: string? }
export type Sign = { holder: Frame, scale: UIScale }

local W, H = 520, 136
local BAR = 0.225 -- how much of the screen the black bar covers: (1 - LETTERBOX.eyesStrip) / 2 in Effects
local GAP = 9 -- between the sign and the picture
local Z = 40

function OddsSign.fit(sign: Sign, screenHeight: number)
	local bar = screenHeight * BAR
	sign.scale.Scale = math.min(1, (bar - GAP * 2) / H)
	sign.holder.Position = UDim2.new(0.5, 0, 0, bar - GAP)
end

function OddsSign.new(root: Instance, find: Find, rng: Random): Sign
	local holder = Western.frame({ Name = "Odds", AnchorPoint = Vector2.new(0.5, 1), Size = UDim2.fromOffset(W, H), ZIndex = Z }, root)
	local plank = Western.plank(holder, W, H, Z, rng)
	plank.holder.Position = Western.CENTER

	local badges = Western.frame({ Name = "Badges", Position = UDim2.fromOffset(0, 8), Size = UDim2.new(1, 0, 0, 38), ZIndex = Z + 5 }, plank.board)
	Theme.list(badges, Enum.FillDirection.Horizontal, 8, Enum.HorizontalAlignment.Center, Enum.VerticalAlignment.Center)
	C.rarityPill(Feed.rarityOfSpecies(AnimalInfo.speciesOf(find.variant)), { textSize = 26, ZIndex = Z + 5, LayoutOrder = 1, Parent = badges })
	local class = AnimalInfo.sizeClass(find.size)
	if class then
		AnimalCard.sizeBadge(class.id, { textSize = 22, ZIndex = Z + 5, LayoutOrder = 2, Parent = badges })
	end
	local finish = Finishes.get(find.finish)
	if finish then
		AnimalCard.finishBadge(finish.id, { textSize = 22, ZIndex = Z + 5, LayoutOrder = 3, Parent = badges })
	end

	-- Both lines shrink to fit, however long the number or the name.
	local function line(name: string, text: string, y: number, h: number, font: Font, color: Color3)
		local l = Western.label({
			Name = name,
			AnchorPoint = Vector2.new(0.5, 0),
			Position = UDim2.new(0.5, 0, 0, y),
			Size = UDim2.new(1, -64, 0, h),
			Text = text,
			TextScaled = true,
			FontFace = font,
			TextColor3 = color,
			ZIndex = Z + 5,
		}, plank.board)
		Western.stroke(l, Western.INK, 2.5, 0, true)
	end
	line("Chance", "ODDS: " .. string.upper(WildOdds.text(WildOdds.chance(find.variant, find.size, find.finish))), 48, 46, Western.CONDENSED, Western.BRASS_LIGHT)
	-- What the odds are of: its species, not its coat.
	local what = AnimalInfo.label(AnimalInfo.speciesOf(find.variant), find.size, find.finish)
	line("What", "for a" .. (if string.find(what, "^[AEIOU]") then "n " else " ") .. what .. " (" .. AnimalInfo.sizeText(find.size) .. ")", 98, 27, Western.SERIF, Western.CREAM)

	return { holder = holder, scale = Western.new("UIScale", {}, holder) }
end

return OddsSign
