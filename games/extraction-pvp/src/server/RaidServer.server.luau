--!strict
-- Raid loop, map blockout, loot, server-validated shooting, extraction, and saved stash.
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local DataStoreService = game:GetService("DataStoreService")
local RunService = game:GetService("RunService")

local Config = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Config"))

-- Remotes ---------------------------------------------------------------
local remotes = Instance.new("Folder")
remotes.Name = "Remotes"
remotes.Parent = ReplicatedStorage
local function remote(name: string, kind: string): Instance
	local r = Instance.new(kind)
	r.Name = name
	r.Parent = remotes
	return r
end
local FireRE = remote("Fire", "RemoteEvent") :: RemoteEvent          -- client -> server: origin, direction
local ReloadRE = remote("Reload", "RemoteEvent") :: RemoteEvent
local HitFx = remote("HitFx", "RemoteEvent") :: RemoteEvent          -- server -> all: tracer
local StateRE = remote("State", "RemoteEvent") :: RemoteEvent        -- server -> client: HUD state
local BuyRF = remote("Buy", "RemoteFunction") :: RemoteFunction      -- client -> server: weapon name
local SellRF = remote("SellAll", "RemoteFunction") :: RemoteFunction

-- Saved data ------------------------------------------------------------
local store = DataStoreService:GetDataStore("ExtractionPvP_v1")
type Profile = { Cash: number, Stash: { string }, Owned: { [string]: boolean }, Equipped: string }
type RaidState = { InRaid: boolean, Bag: { string }, Ammo: number, LastShot: number, Reloading: boolean, ExtractT: number }
local profiles: { [Player]: Profile } = {}
local raid: { [Player]: RaidState } = {}

local function defaultProfile(): Profile
	return { Cash = 0, Stash = {}, Owned = { Pistol = true }, Equipped = "Pistol" }
end

local function load(p: Player)
	local ok, data = pcall(function() return store:GetAsync("u_" .. p.UserId) end)
	local prof = defaultProfile()
	if ok and type(data) == "table" then
		prof.Cash = tonumber(data.Cash) or 0
		prof.Stash = type(data.Stash) == "table" and data.Stash or {}
		prof.Owned = type(data.Owned) == "table" and data.Owned or { Pistol = true }
		prof.Equipped = (type(data.Equipped) == "string" and Config.Weapons[data.Equipped]) and data.Equipped or "Pistol"
	end
	profiles[p] = prof
end

local function save(p: Player)
	local prof = profiles[p]
	if not prof then return end
	pcall(function()
		store:UpdateAsync("u_" .. p.UserId, function() return prof end)
	end)
end

-- HUD sync ---------------------------------------------------------------
local phase, timeLeft = "Lobby", Config.LobbyTime
local function push(p: Player)
	local prof, rs = profiles[p], raid[p]
	if not prof then return end
	StateRE:FireClient(p, {
		Phase = phase, TimeLeft = timeLeft, Cash = prof.Cash, Stash = #prof.Stash,
		Equipped = prof.Equipped, Owned = prof.Owned,
		InRaid = rs and rs.InRaid or false, Bag = rs and rs.Bag or {},
		Ammo = rs and rs.Ammo or 0, Extract = rs and rs.ExtractT or 0,
	})
end

-- Map blockout (faceted cover, no spheres) -------------------------------
local map = Instance.new("Folder")
map.Name = "RaidMap"
map.Parent = workspace
local rng = Random.new()

local function block(size: Vector3, cf: CFrame, color: Color3, parent: Instance): Part
	local b = Instance.new("Part")
	b.Anchored = true
	b.Size = size
	b.CFrame = cf
	b.Color = color
	b.Material = Enum.Material.Concrete
	b.TopSurface = Enum.SurfaceType.Smooth
	b.Parent = parent
	return b
end

local half = Config.MapSize / 2
block(Vector3.new(Config.MapSize, 2, Config.MapSize), CFrame.new(0, -1, 0), Color3.fromRGB(70, 74, 68), map)
for i = 1, 60 do
	local s = Vector3.new(rng:NextNumber(6, 22), rng:NextNumber(4, 14), rng:NextNumber(6, 22))
	local pos = Vector3.new(rng:NextNumber(-half + 20, half - 20), s.Y / 2, rng:NextNumber(-half + 20, half - 20))
	local b = block(s, CFrame.new(pos) * CFrame.Angles(0, math.rad(rng:NextInteger(0, 3) * 45), 0), Color3.fromRGB(95, 92, 84), map)
	-- chamfer cap so cover reads faceted instead of a plain cube
	block(Vector3.new(s.X * 0.8, 1, s.Z * 0.8), b.CFrame * CFrame.new(0, s.Y / 2 + 0.5, 0), Color3.fromRGB(110, 106, 96), map)
end

local lobby = block(Vector3.new(60, 2, 60), CFrame.new(0, 200, 0), Color3.fromRGB(40, 44, 52), workspace)
lobby.Name = "Lobby"
local lobbySpawn = Instance.new("SpawnLocation")
lobbySpawn.Anchored = true
lobbySpawn.Size = Vector3.new(8, 1, 8)
lobbySpawn.CFrame = CFrame.new(0, 201.5, 0)
lobbySpawn.Neutral = true
lobbySpawn.Parent = workspace

-- Extraction zones (corners)
local extracts: { BasePart } = {}
for _, c in { Vector3.new(1, 0, 1), Vector3.new(-1, 0, -1), Vector3.new(1, 0, -1) } do
	local z = block(Vector3.new(16, 0.4, 16), CFrame.new(c.X * (half - 20), 0.2, c.Z * (half - 20)), Color3.fromRGB(40, 220, 120), map)
	z.Name = "Extract"
	z.Material = Enum.Material.Neon
	z.CanCollide = false
	table.insert(extracts, z)
end

-- Loot ------------------------------------------------------------------
local lootFolder = Instance.new("Folder")
lootFolder.Name = "Loot"
lootFolder.Parent = workspace

local totalWeight = 0
for _, l in Config.Loot do totalWeight += l.Weight end
local function rollLoot()
	local r = rng:NextNumber(0, totalWeight)
	for _, l in Config.Loot do
		r -= l.Weight
		if r <= 0 then return l end
	end
	return Config.Loot[1]
end

local function giveItem(p: Player, name: string): boolean
	local rs = raid[p]
	if not rs or not rs.InRaid or #rs.Bag >= Config.MaxCarry then return false end
	table.insert(rs.Bag, name)
	push(p)
	return true
end

local function spawnLoot(name: string, color: Color3, pos: Vector3)
	local item = Instance.new("Part")
	item.Name = name
	item.Size = Vector3.new(1.6, 1.2, 1.6)
	item.Color = color
	item.Material = Enum.Material.Metal
	item.Anchored = true
	item.CanCollide = false
	item.CFrame = CFrame.new(pos) * CFrame.Angles(0, math.rad(45), 0)
	item.Parent = lootFolder
	local prompt = Instance.new("ProximityPrompt")
	prompt.ActionText = "Take"
	prompt.ObjectText = name
	prompt.HoldDuration = 0.4
	prompt.MaxActivationDistance = 9
	prompt.Parent = item
	prompt.Triggered:Connect(function(p)
		if item.Parent and giveItem(p, name) then item:Destroy() end
	end)
end

local function respawnLoot()
	lootFolder:ClearAllChildren()
	for _ = 1, Config.LootSpawnCount do
		local l = rollLoot()
		spawnLoot(l.Name, l.Color, Vector3.new(rng:NextNumber(-half + 10, half - 10), 1, rng:NextNumber(-half + 10, half - 10)))
	end
end

local function lootColor(name: string): Color3
	for _, l in Config.Loot do if l.Name == name then return l.Color end end
	return Color3.new(1, 1, 1)
end

-- Raid entry / exit --------------------------------------------------------
local function toLobby(p: Player)
	local char = p.Character
	local root = char and char:FindFirstChild("HumanoidRootPart") :: BasePart?
	if root then root.CFrame = lobbySpawn.CFrame + Vector3.new(0, 4, 0) end
end

local function endRaidFor(p: Player, extracted: boolean)
	local rs = raid[p]
	if not rs or not rs.InRaid then return end
	rs.InRaid = false
	local prof = profiles[p]
	if extracted and prof then
		for _, item in rs.Bag do table.insert(prof.Stash, item) end
		task.spawn(save, p)
	end
	rs.Bag = {}
	push(p)
end

local function deploy(p: Player)
	local prof = profiles[p]
	local char = p.Character
	local root = char and char:FindFirstChild("HumanoidRootPart") :: BasePart?
	if not prof or not root then return end
	raid[p] = { InRaid = true, Bag = {}, Ammo = Config.Weapons[prof.Equipped].MagSize, LastShot = 0, Reloading = false, ExtractT = 0 }
	root.CFrame = CFrame.new(rng:NextNumber(-half + 30, half - 30), 6, rng:NextNumber(-half + 30, half - 30))
	push(p)
end

-- Combat (server validates rate, ammo, range, and raycasts itself) ---------
local rayParams = RaycastParams.new()
rayParams.FilterType = Enum.RaycastFilterType.Exclude

FireRE.OnServerEvent:Connect(function(p: Player, dir: any)
	local rs, prof = raid[p], profiles[p]
	if not rs or not rs.InRaid or rs.Reloading or not prof or typeof(dir) ~= "Vector3" then return end
	local w = Config.Weapons[prof.Equipped]
	local now = os.clock()
	if now - rs.LastShot < (1 / w.FireRate) * 0.9 or rs.Ammo <= 0 then return end
	local char = p.Character
	local head = char and char:FindFirstChild("Head") :: BasePart?
	local hum = char and char:FindFirstChildOfClass("Humanoid")
	if not head or not hum or hum.Health <= 0 or dir.Magnitude < 0.5 then return end
	rs.LastShot = now
	rs.Ammo -= 1

	local spread = math.rad(w.Spread)
	local d = (CFrame.lookAt(Vector3.zero, dir.Unit) * CFrame.Angles(rng:NextNumber(-spread, spread), rng:NextNumber(-spread, spread), 0)).LookVector
	rayParams.FilterDescendantsInstances = { char, lootFolder }
	local result = workspace:Raycast(head.Position, d * w.Range, rayParams)
	local hitPos = result and result.Position or head.Position + d * w.Range
	if result then
		local model = result.Instance:FindFirstAncestorOfClass("Model")
		local victimHum = model and model:FindFirstChildOfClass("Humanoid")
		local victim = model and Players:GetPlayerFromCharacter(model)
		if victimHum and victimHum.Health > 0 and victim and raid[victim] and raid[victim].InRaid then
			local dmg = w.Damage * (result.Instance.Name == "Head" and 1.8 or 1)
			victimHum:SetAttribute("LastHitBy", p.UserId)
			victimHum:TakeDamage(dmg)
		end
	end
	HitFx:FireAllClients(head.Position, hitPos)
	push(p)
end)

ReloadRE.OnServerEvent:Connect(function(p: Player)
	local rs, prof = raid[p], profiles[p]
	if not rs or not rs.InRaid or rs.Reloading or not prof then return end
	local w = Config.Weapons[prof.Equipped]
	rs.Reloading = true
	task.delay(w.Reload, function()
		if raid[p] == rs then
			rs.Ammo = w.MagSize
			rs.Reloading = false
			push(p)
		end
	end)
end)

-- Shop ------------------------------------------------------------------
BuyRF.OnServerInvoke = function(p: Player, name: any)
	local prof, rs = profiles[p], raid[p]
	if not prof or (rs and rs.InRaid) or type(name) ~= "string" or not Config.Weapons[name] then return false end
	if not prof.Owned[name] then
		local price = Config.Weapons[name].Price
		if prof.Cash < price then return false end
		prof.Cash -= price
		prof.Owned[name] = true
	end
	prof.Equipped = name
	task.spawn(save, p)
	push(p)
	return true
end

SellRF.OnServerInvoke = function(p: Player)
	local prof = profiles[p]
	if not prof then return 0 end
	local total = 0
	for _, item in prof.Stash do
		for _, l in Config.Loot do if l.Name == item then total += l.Value end end
	end
	prof.Cash += total
	prof.Stash = {}
	task.spawn(save, p)
	push(p)
	return total
end

-- Players -----------------------------------------------------------------
Players.PlayerAdded:Connect(function(p)
	load(p)
	p.CharacterAdded:Connect(function(char)
		local hum = char:WaitForChild("Humanoid") :: Humanoid
		hum.WalkSpeed = 20
		push(p)
		hum.Died:Connect(function()
			local rs = raid[p]
			if rs and rs.InRaid then
				-- drop the whole bag where the player fell
				local root = char:FindFirstChild("HumanoidRootPart") :: BasePart?
				if root then
					for _, item in rs.Bag do
						spawnLoot(item, lootColor(item), root.Position + Vector3.new(rng:NextNumber(-3, 3), 0, rng:NextNumber(-3, 3)))
					end
				end
				rs.Bag = {}
				endRaidFor(p, false)
			end
		end)
	end)
end)

Players.PlayerRemoving:Connect(function(p)
	save(p)
	profiles[p] = nil
	raid[p] = nil
end)

game:BindToClose(function()
	for _, p in Players:GetPlayers() do save(p) end
end)

-- Extraction check ----------------------------------------------------------
local function inZone(pos: Vector3, z: BasePart): boolean
	local rel = z.CFrame:PointToObjectSpace(pos)
	return math.abs(rel.X) <= z.Size.X / 2 and math.abs(rel.Z) <= z.Size.Z / 2 and rel.Y < 8
end

RunService.Heartbeat:Connect(function(dt)
	for p, rs in raid do
		if rs.InRaid then
			local char = p.Character
			local root = char and char:FindFirstChild("HumanoidRootPart") :: BasePart?
			local inside = false
			if root then
				for _, z in extracts do if inZone(root.Position, z) then inside = true end end
			end
			local before = rs.ExtractT
			rs.ExtractT = inside and rs.ExtractT + dt or 0
			if rs.ExtractT >= Config.ExtractHoldTime then
				endRaidFor(p, true)
				toLobby(p)
			elseif math.floor(before * 4) ~= math.floor(rs.ExtractT * 4) then
				push(p)
			end
		end
	end
end)

-- Raid loop ---------------------------------------------------------------
while true do
	phase, timeLeft = "Lobby", Config.LobbyTime
	while timeLeft > 0 do
		for _, p in Players:GetPlayers() do push(p) end
		task.wait(1)
		timeLeft -= 1
	end
	if #Players:GetPlayers() >= Config.MinPlayers then
		respawnLoot()
		phase, timeLeft = "Raid", Config.RaidLength
		for _, p in Players:GetPlayers() do deploy(p) end
		while timeLeft > 0 do
			local anyIn = false
			for _, rs in raid do if rs.InRaid then anyIn = true end end
			if not anyIn then break end
			for _, p in Players:GetPlayers() do push(p) end
			task.wait(1)
			timeLeft -= 1
		end
		-- Time ran out: anyone still inside is MIA and loses their bag.
		for _, p in Players:GetPlayers() do
			if raid[p] and raid[p].InRaid then
				endRaidFor(p, false)
				toLobby(p)
			end
		end
	end
end
