--!strict
-- Input, tracers and HUD. The client only asks; the server decides.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local UserInputService = game:GetService("UserInputService")
local RunService = game:GetService("RunService")
local Debris = game:GetService("Debris")

local Config = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Config"))
local remotes = ReplicatedStorage:WaitForChild("Remotes")
local FireRE = remotes:WaitForChild("Fire") :: RemoteEvent
local ReloadRE = remotes:WaitForChild("Reload") :: RemoteEvent
local HitFx = remotes:WaitForChild("HitFx") :: RemoteEvent
local StateRE = remotes:WaitForChild("State") :: RemoteEvent
local BuyRF = remotes:WaitForChild("Buy") :: RemoteFunction
local SellRF = remotes:WaitForChild("SellAll") :: RemoteFunction

local player = Players.LocalPlayer
local mouse = player:GetMouse()
local state: any = { Phase = "Lobby", TimeLeft = 0, Cash = 0, Stash = 0, Equipped = "Pistol", Owned = {}, InRaid = false, Bag = {}, Ammo = 0, Extract = 0 }

-- Style tokens
local BG = Color3.fromRGB(14, 16, 20)
local ACCENT = Color3.fromRGB(46, 214, 128)
local WARN = Color3.fromRGB(240, 170, 40)
local TEXT = Color3.fromRGB(225, 228, 232)

local gui = Instance.new("ScreenGui")
gui.Name = "RaidHUD"
gui.ResetOnSpawn = false
gui.IgnoreGuiInset = true
gui.Parent = player:WaitForChild("PlayerGui")

local function panel(size: UDim2, pos: UDim2, anchor: Vector2): Frame
	local f = Instance.new("Frame")
	f.Size, f.Position, f.AnchorPoint = size, pos, anchor
	f.BackgroundColor3 = BG
	f.BackgroundTransparency = 0.25
	f.Parent = gui
	local c = Instance.new("UICorner"); c.CornerRadius = UDim.new(0, 6); c.Parent = f
	local s = Instance.new("UIStroke"); s.Color = ACCENT; s.Transparency = 0.7; s.Parent = f
	return f
end

local function label(parent: Instance, text: string, size: UDim2, pos: UDim2, font: Enum.Font, ts: number): TextLabel
	local l = Instance.new("TextLabel")
	l.BackgroundTransparency = 1
	l.Size, l.Position = size, pos
	l.Font = font
	l.TextSize = ts
	l.TextColor3 = TEXT
	l.TextXAlignment = Enum.TextXAlignment.Left
	l.Text = text
	l.Parent = parent
	return l
end

-- Top center: phase + timer
local top = panel(UDim2.fromOffset(240, 54), UDim2.new(0.5, 0, 0, 12), Vector2.new(0.5, 0))
local phaseL = label(top, "LOBBY", UDim2.new(1, -16, 0, 20), UDim2.fromOffset(8, 4), Enum.Font.GothamBlack, 16)
local timerL = label(top, "0:00", UDim2.new(1, -16, 0, 24), UDim2.fromOffset(8, 26), Enum.Font.Code, 22)
timerL.TextColor3 = ACCENT

-- Bottom right: ammo + weapon
local ammoP = panel(UDim2.fromOffset(200, 64), UDim2.new(1, -16, 1, -16), Vector2.new(1, 1))
local weaponL = label(ammoP, "PISTOL", UDim2.new(1, -16, 0, 18), UDim2.fromOffset(8, 6), Enum.Font.GothamBold, 14)
local ammoL = label(ammoP, "12 / 12", UDim2.new(1, -16, 0, 30), UDim2.fromOffset(8, 26), Enum.Font.Code, 28)

-- Bottom left: bag
local bagP = panel(UDim2.fromOffset(260, 150), UDim2.new(0, 16, 1, -16), Vector2.new(0, 1))
local bagL = label(bagP, "", UDim2.new(1, -16, 1, -12), UDim2.fromOffset(8, 6), Enum.Font.Code, 15)
bagL.TextYAlignment = Enum.TextYAlignment.Top

-- Center: extract progress bar
local exP = panel(UDim2.fromOffset(300, 34), UDim2.new(0.5, 0, 0.7, 0), Vector2.new(0.5, 0.5))
local exFill = Instance.new("Frame")
exFill.BackgroundColor3 = ACCENT
exFill.BorderSizePixel = 0
exFill.Size = UDim2.fromScale(0, 1)
exFill.Parent = exP
local exL = label(exP, "EXTRACTING", UDim2.fromScale(1, 1), UDim2.fromOffset(0, 0), Enum.Font.GothamBlack, 16)
exL.TextXAlignment = Enum.TextXAlignment.Center

-- Lobby: trader panel
local shop = panel(UDim2.fromOffset(320, 260), UDim2.new(1, -16, 0.5, 0), Vector2.new(1, 0.5))
local cashL = label(shop, "", UDim2.new(1, -16, 0, 40), UDim2.fromOffset(8, 6), Enum.Font.Code, 16)
local list = Instance.new("UIListLayout")
local btnHolder = Instance.new("Frame")
btnHolder.BackgroundTransparency = 1
btnHolder.Size = UDim2.new(1, -16, 1, -56)
btnHolder.Position = UDim2.fromOffset(8, 50)
btnHolder.Parent = shop
list.Padding = UDim.new(0, 6)
list.Parent = btnHolder

local buttons: { [string]: TextButton } = {}
local function button(text: string, onClick: () -> ()): TextButton
	local b = Instance.new("TextButton")
	b.Size = UDim2.new(1, 0, 0, 36)
	b.BackgroundColor3 = Color3.fromRGB(30, 34, 40)
	b.TextColor3 = TEXT
	b.Font = Enum.Font.GothamBold
	b.TextSize = 14
	b.Text = text
	b.AutoButtonColor = true
	b.Parent = btnHolder
	local c = Instance.new("UICorner"); c.CornerRadius = UDim.new(0, 4); c.Parent = b
	b.Activated:Connect(onClick)
	return b
end

button("SELL STASH", function() SellRF:InvokeServer() end)
for name, w in Config.Weapons do
	buttons[name] = button(name, function() BuyRF:InvokeServer(name) end)
end

local function fmt(t: number): string
	return string.format("%d:%02d", t // 60, t % 60)
end

local function render()
	phaseL.Text = state.InRaid and "RAID — EXTRACT TO KEEP LOOT" or (state.Phase == "Raid" and "RAID IN PROGRESS" or "LOBBY — NEXT RAID IN")
	timerL.Text = fmt(state.TimeLeft)
	timerL.TextColor3 = (state.InRaid and state.TimeLeft < 60) and WARN or ACCENT
	weaponL.Text = string.upper(state.Equipped)
	ammoL.Text = string.format("%d / %d", state.Ammo, Config.Weapons[state.Equipped].MagSize)
	ammoP.Visible = state.InRaid
	local lines = { string.format("BAG %d/%d", #state.Bag, Config.MaxCarry) }
	for _, item in state.Bag do table.insert(lines, "• " .. item) end
	bagL.Text = table.concat(lines, "\n")
	bagP.Visible = state.InRaid
	exP.Visible = state.InRaid and state.Extract > 0
	exFill.Size = UDim2.fromScale(math.clamp(state.Extract / Config.ExtractHoldTime, 0, 1), 1)
	shop.Visible = not state.InRaid
	cashL.Text = string.format("CASH  $%d\nSTASH %d items", state.Cash, state.Stash)
	for name, b in buttons do
		local owned = state.Owned[name]
		b.Text = (state.Equipped == name and "▶ " or "") .. name .. (owned and "" or string.format("  —  $%d", Config.Weapons[name].Price))
		b.TextColor3 = state.Equipped == name and ACCENT or TEXT
	end
end

StateRE.OnClientEvent:Connect(function(s)
	state = s
	render()
end)

-- Shooting: hold mouse for automatic fire at the weapon's rate.
local firing = false
local lastShot = 0
UserInputService.InputBegan:Connect(function(input, processed)
	if processed then return end
	if input.UserInputType == Enum.UserInputType.MouseButton1 then firing = true end
	if input.KeyCode == Enum.KeyCode.R and state.InRaid then ReloadRE:FireServer() end
end)
UserInputService.InputEnded:Connect(function(input)
	if input.UserInputType == Enum.UserInputType.MouseButton1 then firing = false end
end)

RunService.RenderStepped:Connect(function()
	if not firing or not state.InRaid then return end
	local w = Config.Weapons[state.Equipped]
	local now = os.clock()
	if now - lastShot < 1 / w.FireRate then return end
	lastShot = now
	if state.Ammo <= 0 then
		ReloadRE:FireServer()
		return
	end
	local head = player.Character and player.Character:FindFirstChild("Head") :: BasePart?
	if head then FireRE:FireServer((mouse.Hit.Position - head.Position)) end
end)

-- Tracers
HitFx.OnClientEvent:Connect(function(from: Vector3, to: Vector3)
	local len = (to - from).Magnitude
	local t = Instance.new("Part")
	t.Anchored, t.CanCollide, t.CanQuery, t.CastShadow = true, false, false, false
	t.Material = Enum.Material.Neon
	t.Color = Color3.fromRGB(255, 220, 140)
	t.Size = Vector3.new(0.08, 0.08, len)
	t.CFrame = CFrame.lookAt(from, to) * CFrame.new(0, 0, -len / 2)
	t.Parent = workspace
	Debris:AddItem(t, 0.06)
end)

render()
