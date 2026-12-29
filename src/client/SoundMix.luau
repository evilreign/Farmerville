--!strict
-- Every sound of the game goes through one of two groups, which the settings menu turns up and down.
--   SoundMix.music(sound), SoundMix.effect(sound)   right after making one
--   SoundMix.set(music, sounds)                     each 0 to 1; 1 is as loud as it was made
--   SoundMix.start()                                once: also the footsteps, jumps and splashes that Roblox adds
local Players = game:GetService("Players")
local SoundService = game:GetService("SoundService")

local SoundMix = {}

local function group(name: string): SoundGroup
	local made = Instance.new("SoundGroup")
	made.Name = name
	made.Volume = 1
	made.Parent = SoundService
	return made
end
local MUSIC, SOUNDS = group("Music"), group("Sounds")

function SoundMix.music(sound: Sound)
	sound.SoundGroup = MUSIC
end

function SoundMix.effect(sound: Sound)
	sound.SoundGroup = SOUNDS
end

function SoundMix.set(music: number, sounds: number)
	MUSIC.Volume, SOUNDS.Volume = music, sounds
end

function SoundMix.start()
	local function onPart(inst: Instance)
		if inst:IsA("Sound") and not inst.SoundGroup then
			SoundMix.effect(inst)
		end
	end
	local function onCharacter(character: Model)
		character.DescendantAdded:Connect(onPart)
		for _, inst in character:GetDescendants() do
			onPart(inst)
		end
	end
	local function onPlayer(player: Player)
		player.CharacterAdded:Connect(onCharacter)
		if player.Character then
			onCharacter(player.Character)
		end
	end
	Players.PlayerAdded:Connect(onPlayer)
	for _, player in Players:GetPlayers() do
		onPlayer(player)
	end
end

return SoundMix
