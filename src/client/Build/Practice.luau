--!strict
-- Things to practise with in build mode (Tutorial/BuildLesson.luau). They stand in for the
-- player's own: only this player sees them, and nothing about them goes to the server, so
-- nothing on the farm or in the bag can move or get lost meanwhile.
--   local practice = Practice.new({ [itemId] = count }, itemsFolder)
--   practice:call(name, payload) -> { ok, error? }   answers in the server's place
--   practice:count(itemId), practice:owns(model), practice:find(itemId) -> Model?
--   practice.wanted     the one of them the lesson asks to pick now, if any: only that one can be
--   practice.did[what]   how often: every call's name, and Turn, Cancel, Snap, Tab_<id>
--   practice:clean()     takes it all off the farm again
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Shared = ReplicatedStorage:FindFirstChild("Shared") or ReplicatedStorage:WaitForChild("Shared")
local Catalog = require(Shared.Config.Catalog)
local Models = require(Shared.Models)

local Practice = {}
Practice.__index = Practice

function Practice.new(inventory: { [string]: number }, itemsFolder: () -> Instance?): any
	return setmetatable({
		inventory = table.clone(inventory),
		itemsFolder = itemsFolder,
		models = {} :: { [string]: Model }, -- by uid
		did = {} :: { [string]: number },
		wanted = nil :: Model?,
		nextId = 0,
	}, Practice)
end

function Practice.note(self: any, what: string)
	self.did[what] = (self.did[what] or 0) + 1
end

function Practice.count(self: any, itemId: string): number
	return self.inventory[itemId] or 0
end

function Practice.owns(self: any, model: Instance?): boolean
	local uid = model and model:GetAttribute("Uid")
	return uid ~= nil and self.models[uid] == model
end

function Practice.find(self: any, itemId: string): Model?
	for _, model in self.models do
		if model.Parent and model:GetAttribute("ItemId") == itemId then
			return model
		end
	end
	return nil
end

function Practice.stand(self: any, model: Model, cf: CFrame, uid: string?): boolean
	local folder = self.itemsFolder()
	if not folder then
		model:Destroy()
		return false
	end
	if not uid then
		self.nextId += 1
		uid = "practice" .. self.nextId
	end
	model:SetAttribute("Uid", uid)
	model:PivotTo(cf)
	model.Parent = folder
	self.models[uid :: string] = model
	return true
end

local calls: { [string]: (self: any, payload: any) -> boolean } = {}

function calls.Place(self, payload)
	if self:count(payload.itemId) < 1 or not self:stand(Models.build(payload.itemId), payload.cframe) then
		return false
	end
	self.inventory[payload.itemId] -= 1
	return true
end

-- As the server does it: sections of at most 8 studs.
function calls.PlaceFence(self, payload)
	local a: Vector3, b: Vector3 = payload.a, payload.b
	local way = (b - a) * Vector3.new(1, 0, 1)
	local n = math.ceil(way.Magnitude / Catalog.FENCE_SECTION_LENGTH - 1e-3)
	if n < 1 or self:count(payload.itemId) < n then
		return false
	end
	local dir, len = way.Unit, way.Magnitude / n
	for i = 1, n do
		local middle = a + dir * (len * (i - 0.5))
		local cf = CFrame.fromMatrix(Vector3.new(middle.X, payload.ys[i] or a.Y, middle.Z), dir, Vector3.yAxis)
		if not self:stand(Models.buildFence(payload.itemId, len), cf) then
			return false
		end
		self.inventory[payload.itemId] -= 1
	end
	return true
end

function calls.Move(self, payload)
	local model = self.models[payload.uid]
	if model then
		model:PivotTo(payload.cframe)
	end
	return model ~= nil
end

function calls.Store(self, payload)
	local model = self.models[payload.uid]
	if not model then
		return false
	end
	local id = model:GetAttribute("ItemId") :: string
	self.models[payload.uid] = nil
	model:Destroy()
	self.inventory[id] = self:count(id) + 1
	return true
end

function calls.SetGate(self, payload)
	local model = self.models[payload.uid]
	if not model then
		return false
	end
	local cf = model:GetPivot()
	local new = Models.buildFence(model:GetAttribute("ItemId") :: string, model:GetAttribute("FenceLength") :: number, if payload.gate then 1 else nil)
	model:Destroy()
	return self:stand(new, cf, payload.uid)
end

function Practice.call(self: any, name: string, payload: any): { ok: boolean, error: string? }
	local answer = calls[name]
	if not answer or not answer(self, payload) then
		return { ok = false, error = "That can't be practised." }
	end
	self:note(name)
	return { ok = true }
end

function Practice.clean(self: any)
	for _, model in self.models do
		model:Destroy()
	end
	table.clear(self.models)
end

return Practice
