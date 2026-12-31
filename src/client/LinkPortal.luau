--!strict
-- A world's portal that a player has to link before it works, such as the one in World 2's hub
-- (server/World/Portal.luau, attribute Link). Until then it stands dead on their screen: grey
-- runes, no swirl, no light. Holding its prompt wakes it, and from then on every world portal
-- goes there. The server keeps who has linked it (MineService).
--   LinkPortal.start()
local CollectionService = game:GetService("CollectionService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local TweenService = game:GetService("TweenService")

local Worlds = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Config"):WaitForChild("Worlds"))
local Net = require(script.Parent.Net)
local State = require(script.Parent.State)
local Notifications = require(script.Parent.UI.Notifications)
local WorldUI = require(script.Parent.UI.WorldUI)

local LinkPortal = {}

local TAG = "FV_WorldPortal"
local HOLD_SECONDS = 2.5
local STONE = Color3.fromRGB(104, 106, 122) -- its runes and crystals while it is dead
local DARK = Color3.fromRGB(26, 28, 40) -- and what fills the ring
local LIT = { Runes = true, Crystals = true } -- these light up while the player holds
-- When each part of the swirl comes back, in seconds, from the middle outwards.
local WAKE = { SwirlCore = 0, SwirlBack = 0.2, SwirlArms3 = 0.5, SwirlArms2 = 0.8, SwirlArms1 = 1.1, Mote = 1.4 }
local WAKE_SECONDS = 0.9

type Look = { color: Color3, material: Enum.Material, transparency: number }
-- `looks` is how each part looks awake. Never a weak table: Roblox drops an Instance key from one
-- while the part still stands there, and the dead look would then be taken for its own.
type Portal = { model: Model, link: string, awake: boolean, prompt: ProximityPrompt, breath: { Tween }, looks: { [BasePart]: Look } }
local portals: { [Instance]: Portal } = {}
local linking = false

local function parts(portal: Portal): { BasePart }
	local list = {}
	for _, d in portal.model:GetDescendants() do
		if d:IsA("BasePart") and (LIT[d.Name] or WAKE[d.Name]) then
			if not portal.looks[d] then
				portal.looks[d] = { color = d.Color, material = d.Material, transparency = d.Transparency }
			end
			table.insert(list, d)
		end
	end
	return list
end

-- Its lights, sparks and trails, and the menu's prompt.
local function power(portal: Portal, on: boolean)
	for _, d in portal.model:GetDescendants() do
		if d:IsA("ParticleEmitter") or d:IsA("Trail") or d:IsA("Light") or (d:IsA("ProximityPrompt") and d.Name == "PortalPrompt") then
			(d :: any).Enabled = on
		end
	end
	portal.model:SetAttribute("Asleep", if on then nil else true)
	for _, tween in portal.breath do
		tween:Cancel()
	end
	portal.breath = if on then WorldUI.breathe(portal.model) else {}
end

local function sleep(portal: Portal)
	portal.awake = false
	power(portal, false)
	for _, part in parts(portal) do
		part.Material = Enum.Material.SmoothPlastic
		if LIT[part.Name] then
			part.Color = STONE
		elseif part.Name == "SwirlBack" then
			part.Color = DARK
		else
			part.Transparency = 1
		end
	end
end

local function look(portal: Portal)
	portal.awake = true
	for _, part in parts(portal) do
		local own = portal.looks[part]
		part.Material, part.Color, part.Transparency = own.material, own.color, own.transparency
	end
	power(portal, true)
end

-- The runes fill with light while the player holds, and go out again if they let go.
local function charge(portal: Portal, on: boolean)
	local info = TweenInfo.new(if on then HOLD_SECONDS else 0.4, Enum.EasingStyle.Quad, Enum.EasingDirection.In)
	for _, part in parts(portal) do
		if LIT[part.Name] then
			local own = portal.looks[part]
			part.Material = if on then own.material else Enum.Material.SmoothPlastic
			TweenService:Create(part, info, { Color = if on then own.color else STONE }):Play()
		end
	end
end

local function wake(portal: Portal)
	portal.awake = true
	for _, part in parts(portal) do
		local own = portal.looks[part]
		part.Material = own.material
		if LIT[part.Name] then
			part.Color = own.color
		else
			local info = TweenInfo.new(WAKE_SECONDS, Enum.EasingStyle.Quad, Enum.EasingDirection.Out, 0, false, WAKE[part.Name])
			TweenService:Create(part, info, { Transparency = own.transparency, Color = own.color }):Play()
		end
	end
	task.delay(WAKE.SwirlArms1, function()
		if portal.awake then
			power(portal, true)
		end
	end)
end

local function refresh()
	for _, portal in portals do
		local linked = State.current.unlocks[portal.link] == true
		if linked and not portal.awake and not linking then
			look(portal)
		elseif not linked and portal.awake and not linking then
			sleep(portal)
		end
		portal.prompt.Enabled = not linked and not linking and State.current.mineOpen
	end
end

local function link(portal: Portal)
	local world = Worlds.get(portal.model:GetAttribute("WorldId"))
	if linking or not world then
		return
	end
	linking = true
	portal.prompt.Enabled = false
	local result = Net.call("LinkPortal", { worldId = world.id })
	if result.ok then
		wake(portal)
		Notifications.show(world.name .. " is linked! Any world portal can bring you here now.", "success")
	else
		charge(portal, false)
	end
	linking = false
	refresh()
end

local function add(model: Instance)
	local name = model:GetAttribute("Link")
	local gate = model:FindFirstChild("Gate")
	if portals[model] or type(name) ~= "string" or not model:IsA("Model") or not gate then
		return
	end
	local prompt = Instance.new("ProximityPrompt")
	prompt.Name = "LinkPrompt"
	prompt.ActionText = "Link this world"
	prompt.ObjectText = "Dead portal"
	prompt.HoldDuration = HOLD_SECONDS
	prompt.MaxActivationDistance = 16
	prompt.RequiresLineOfSight = false
	prompt.Enabled = false
	prompt.Parent = gate
	local portal: Portal = { model = model, link = name, awake = false, prompt = prompt, breath = {}, looks = {} }
	portals[model] = portal
	local done = false
	prompt.PromptButtonHoldBegan:Connect(function()
		done = false
		charge(portal, true)
	end)
	prompt.PromptButtonHoldEnded:Connect(function()
		-- Holding to the end fires Triggered too, before or after this.
		task.defer(function()
			if not done and not linking and not portal.awake then
				charge(portal, false)
			end
		end)
	end)
	prompt.Triggered:Connect(function()
		done = true
		link(portal)
	end)
	if State.current.unlocks[name] then
		look(portal)
	else
		sleep(portal)
	end
	refresh()
end

local function remove(model: Instance)
	local portal = portals[model]
	if portal then
		portals[model] = nil
		look(portal) -- it may come back as we leave it
		for _, tween in portal.breath do
			tween:Cancel()
		end
		portal.prompt:Destroy()
	end
end

function LinkPortal.start()
	CollectionService:GetInstanceAddedSignal(TAG):Connect(add)
	CollectionService:GetInstanceRemovedSignal(TAG):Connect(remove)
	for _, model in CollectionService:GetTagged(TAG) do
		add(model)
	end
	State.Changed:Connect(refresh)
end

return LinkPortal
