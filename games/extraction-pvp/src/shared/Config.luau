--!strict
-- Tuning for the raid loop, weapons and loot. Server is the source of truth.
local Config = {}

Config.RaidLength = 420        -- seconds per raid
Config.LobbyTime = 15          -- seconds between raids
Config.MinPlayers = 1
Config.ExtractHoldTime = 6     -- seconds standing in an extract zone
Config.MaxCarry = 8            -- backpack slots per raid

Config.Weapons = {
	Pistol = { Damage = 22, FireRate = 4,  Range = 220, Spread = 0.6, MagSize = 12, Reload = 1.4, Price = 0 },
	SMG    = { Damage = 14, FireRate = 12, Range = 160, Spread = 1.4, MagSize = 30, Reload = 1.9, Price = 600 },
	Rifle  = { Damage = 30, FireRate = 7,  Range = 400, Spread = 0.4, MagSize = 25, Reload = 2.2, Price = 1800 },
}

-- Loot table: Weight = how often it spawns, Value = sell price at the stash.
Config.Loot = {
	{ Name = "Scrap Wire",   Value = 40,  Weight = 40, Color = Color3.fromRGB(150, 120, 90) },
	{ Name = "Battery Cell", Value = 120, Weight = 25, Color = Color3.fromRGB(60, 200, 120) },
	{ Name = "Med Kit",      Value = 180, Weight = 15, Color = Color3.fromRGB(220, 60, 60) },
	{ Name = "Data Drive",   Value = 450, Weight = 8,  Color = Color3.fromRGB(60, 160, 230) },
	{ Name = "Gold Circuit", Value = 1200, Weight = 2, Color = Color3.fromRGB(240, 190, 40) },
}

Config.LootSpawnCount = 40
Config.MapSize = 360
return Config
