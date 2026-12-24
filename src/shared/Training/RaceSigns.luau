--!strict
-- Writes a name on the board of a training arch (its "Sign" part), on both sides.

local RaceSigns = {}

local NAME_FONT = Font.fromEnum(Enum.Font.FredokaOne)

function RaceSigns.write(arch: Instance, text: string, color: Color3)
	local sign = arch:FindFirstChild("Sign", true)
	if not (sign and sign:IsA("BasePart")) then
		return
	end
	-- Studio may have turned the mesh, so write on both wide sides.
	local s = sign.Size
	local faces = if s.Z <= s.X then { Enum.NormalId.Front, Enum.NormalId.Back } else { Enum.NormalId.Left, Enum.NormalId.Right }
	for _, face in faces do
		local gui = Instance.new("SurfaceGui")
		gui.Name = "Text_" .. face.Name
		gui.Face = face
		gui.SizingMode = Enum.SurfaceGuiSizingMode.PixelsPerStud
		gui.PixelsPerStud = 40
		gui.LightInfluence = 0.6
		gui.MaxDistance = 260
		local label = Instance.new("TextLabel")
		label.BackgroundTransparency = 1
		label.AnchorPoint = Vector2.new(0.5, 0.5)
		label.Position = UDim2.fromScale(0.5, 0.5)
		label.Size = UDim2.fromScale(0.9, 0.7)
		label.FontFace = NAME_FONT
		label.TextScaled = true
		label.Text = text
		label.TextColor3 = color
		label.Parent = gui
		gui.Parent = sign
	end
end

return RaceSigns
