-- The weather and time of day of each arena: snow and fog on the Christmas arenas, a foggy night on the Halloween ones,
-- night in space and sunshine elsewhere. Sumo.lua applies it when an arena's obstacles spawn (a round starts, a player
-- joins during one, an admin shows an arena) and puts the level's own environment back when they are removed.
-- An arena in arenas.json can change its theme or single values with an optional "environment" object, for example
--   "environment": {"theme": "night", "fog": 0.01}
-- Fields: theme (a key of THEMES), time (0 is noon, 0.5 midnight), fog (the level's fogDensity, 0.05 is thick),
-- clouds (0 to 1) and snow (true or false).
-- Tests: tests/arenaEnvironment_test.lua
local M = {}

local logTag = "SumoEnvironment"
local SNOW_NAME = "sumoArenaSnow"
local SNOW_DATABLOCK = "Snow_menu" -- a PrecipitationData of the game, art/datablocks/managedDatablocks.datablocks.json
local SNOW_FIELDS = { -- the box of snow follows the camera
	numDrops = 4000, boxWidth = 60, boxHeight = 40, dropSize = 0.15, splashSize = 0, splashMS = 0,
	minSpeed = 0.3, maxSpeed = 0.6, minMass = 4, maxMass = 5, useTurbulence = 1, maxTurbulence = 0.2,
	turbulenceSpeed = 0.2, useWind = 0, doCollision = 0, hitVehicles = 0, followCam = 1, fadeDist = 22, fadeDistEnd = 30,
}

M.THEMES = {
	day = {time = 0.08, clouds = 0.15, fog = 0.001, snow = false}, -- just after noon, so there are some shadows
	christmas = {time = 0.12, clouds = 1, fog = 0.012, snow = true},
	spooky = {time = 0.5, clouds = 0.3, fog = 0.02, snow = false},
	night = {time = 0.5, clouds = 0, fog = 0, snow = false}, -- clear sky with stars
	lanterns = {time = 0.47, clouds = 0.2, fog = 0.003, snow = false}, -- late evening, the lanterns are lit
	spring = {time = 0.92, clouds = 0.3, fog = 0.001, snow = false}, -- a fresh morning
	autumn = {time = 0.18, clouds = 0.4, fog = 0.003, snow = false}, -- afternoon
	sunset = {time = 0.235, clouds = 0.3, fog = 0.004, snow = false},
}

local function themeOf(names, theme, list)
	for _, name in ipairs(names) do list[name] = theme end
end
M.ARENA_THEMES = {} -- every arena that isn't listed gets day
themeOf({"Christmas", "GingerbreadVillage", "SnowGlobe", "ToyExpress", "IceRink", "YuleLog", "NorthPole", "SpiralTree",
	"ChristmasWreath", "ChristmasPeak", "ChristmasSleighs", "ChristmasCrater", "ChristmasSnowflake", "ChristmasTree",
	"ChristmasCanyon"}, "christmas", M.ARENA_THEMES)
themeOf({"JackOLantern", "WitchCauldron", "Graveyard", "SpiderWeb", "HauntedBallroom", "BoneSerpent", "MadLab",
	"CreepyCarnival"}, "spooky", M.ARENA_THEMES)
themeOf({"StarCarrier", "ShuttleLaunch", "RingStation", "Shipyard", "MoonBase", "AsteroidBelt",
	"MirrorCity"}, "night", M.ARENA_THEMES) -- MirrorCity: its neon city blocks
themeOf({"LanternTemple", "DragonRing"}, "lanterns", M.ARENA_THEMES)
themeOf({"EggBasket", "CrackedEgg", "BunnyBurrow", "ChocolateFactory"}, "spring", M.ARENA_THEMES)
themeOf({"ThanksGiving"}, "autumn", M.ARENA_THEMES)
themeOf({"VolcanoClimb"}, "sunset", M.ARENA_THEMES)

local current = nil -- the environment of the arena that is shown, nil when the level has its own
local levelEnvironment = nil -- what the level had before the first arena changed it
local snowObject = nil

-- The environment for an arena: its theme, with what arenas.json sets for it on top. arenaData is the arena's entry.
function M.forArena(arena, arenaData)
	local override = type(arenaData) == "table" and type(arenaData.environment) == "table" and arenaData.environment or {}
	local theme = M.THEMES[override.theme] and override.theme or M.ARENA_THEMES[arena] or "day"
	local environment = {theme = theme}
	for key, value in pairs(M.THEMES[theme]) do environment[key] = value end
	for _, key in ipairs({"time", "fog", "clouds"}) do
		if tonumber(override[key]) then environment[key] = tonumber(override[key]) end
	end
	if type(override.snow) == "boolean" then environment.snow = override.snow end
	return environment
end

local function removeSnow()
	if snowObject then
		local ok = pcall(function() snowObject:delete() end)
		if not ok then log('W', logTag, "Could not remove the snow") end
	end
	snowObject = nil
end

local function addSnow()
	if snowObject then return end
	if not scenetree.findObject(SNOW_DATABLOCK) then
		log('W', logTag, "No snow, the game has no " .. SNOW_DATABLOCK)
		return
	end
	local ok, result = pcall(function()
		local snow = createObject("Precipitation")
		snow.canSave = false
		snow:setField("dataBlock", 0, SNOW_DATABLOCK)
		for field, value in pairs(SNOW_FIELDS) do snow:setField(field, 0, tostring(value)) end
		snow:registerObject(SNOW_NAME)
		local group = scenetree.MissionCleanup or scenetree.MissionGroup -- MissionCleanup goes with the level
		if group then group:addObject(snow) end
		return snow
	end)
	if ok then snowObject = result else log('E', logTag, "Could not add snow: " .. tostring(result)) end
end

local function readLevelEnvironment()
	local timeOfDay = core_environment.getTimeOfDay()
	return {
		time = timeOfDay and timeOfDay.time,
		play = timeOfDay and timeOfDay.play,
		fog = core_environment.getFogDensity(),
		clouds = core_environment.getCloudCover(),
	}
end

local function set(environment)
	if environment.time then core_environment.setTimeOfDay({time = environment.time, play = environment.play or false}) end
	if environment.fog then core_environment.setFogDensity(environment.fog) end
	if environment.clouds then core_environment.setCloudCover(environment.clouds) end
end

-- Applies the environment of the arena that is shown again, for when something else changed it. Does nothing when the
-- level has its own.
function M.reapply()
	if not current then return end
	set(current)
	if current.snow then addSnow() else removeSnow() end
end

function M.applyArena(arena, arenaData)
	if not levelEnvironment then levelEnvironment = readLevelEnvironment() end
	current = M.forArena(arena, arenaData)
	log('I', logTag, "Arena " .. tostring(arena) .. " gets the " .. current.theme .. " environment")
	M.reapply()
end

function M.restore() -- the arena is gone, back to what the level had
	removeSnow()
	current = nil
	if not levelEnvironment then return end
	set(levelEnvironment)
	levelEnvironment = nil
end

function M.getCurrent() -- the arena's environment, or nil when the level has its own
	return current
end

function M.onClientEndMission() -- the level and the snow in it are gone, the next level has its own environment
	current, levelEnvironment, snowObject = nil, nil, nil
end

function M.onExtensionUnloaded()
	M.restore()
end

return M
