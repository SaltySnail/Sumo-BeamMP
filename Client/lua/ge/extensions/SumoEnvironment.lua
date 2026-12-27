-- The weather and time of day of each arena: snow and fog on the Christmas arenas, a foggy night on the Halloween ones,
-- night in space and sunshine elsewhere. Sumo.lua applies it when an arena's obstacles spawn (a round starts, a player
-- joins during one, an admin shows an arena) and puts the level's own environment back when they are removed.
-- An arena in arenas.json can change its theme or single values with an optional "environment" object, for example
--   "environment": {"theme": "night", "fog": 0.01}
-- Fields: theme (a key of THEMES), time (0 is noon, 0.5 midnight), fog (the level's fogDensity, 0.05 is thick),
-- clouds (0 to 1), snow (true or false) and lights ("on", "off", or "auto" to burn at night like the level's own lights).
-- Admins set it in the arena editor of the admin menu (SumoAdmin app), which
-- previews it here and saves it on the server with sumoSaveArenaEnvironment.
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
-- The game switches every light with nightLight set (the arena lights, see spawnSumoObstacles in Sumo.lua) on when the
-- time is inside the level's night window: the LevelInfo fields nightLightsNightStart and nightLightsNightEnd, or the
-- sun when they are empty. "on" and "off" set that window for the arena, "auto" leaves the level's.
M.LIGHT_WINDOWS = {
	on = {start = "0.99999", ["end"] = "0.99998"}, -- wraps around midnight and covers the whole day but a moment
	off = {start = "0.5", ["end"] = "0.5"}, -- an empty window
}
-- Pictures of arenas at night are taken at dusk instead, with little fog and the arena lights on (unless they are off),
-- so they show the arena and still look dark.
local DARK_FROM, DARK_TO = 0.25, 0.75 -- times that count as night
local PICTURE_DUSK = 0.25 -- just after sunset
local PICTURE_MAX_FOG = 0.002

M.THEMES = {
	day = {time = 0.08, clouds = 0.15, fog = 0.001, snow = false, lights = "auto"}, -- just after noon, so there are some shadows
	christmas = {time = 0.12, clouds = 1, fog = 0.012, snow = true, lights = "on"}, -- the Christmas lights burn all day
	spooky = {time = 0.5, clouds = 0.3, fog = 0.02, snow = false, lights = "auto"},
	night = {time = 0.5, clouds = 0, fog = 0, snow = false, lights = "auto"}, -- clear sky with stars
	lanterns = {time = 0.47, clouds = 0.2, fog = 0.003, snow = false, lights = "auto"}, -- late evening, the lanterns are lit
	spring = {time = 0.92, clouds = 0.3, fog = 0.001, snow = false, lights = "auto"}, -- a fresh morning
	autumn = {time = 0.18, clouds = 0.4, fog = 0.003, snow = false, lights = "auto"}, -- afternoon
	sunset = {time = 0.235, clouds = 0.3, fog = 0.004, snow = false, lights = "auto"},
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
	"MirrorCity", "EventHorizon", "MoonlitFountain"}, "night", M.ARENA_THEMES) -- MirrorCity: its neon city blocks
themeOf({"LanternTemple", "DragonRing"}, "lanterns", M.ARENA_THEMES)
themeOf({"EggBasket", "CrackedEgg", "BunnyBurrow", "ChocolateFactory"}, "spring", M.ARENA_THEMES)
themeOf({"ThanksGiving"}, "autumn", M.ARENA_THEMES)
themeOf({"VolcanoClimb", "RuneCircle"}, "sunset", M.ARENA_THEMES)

local current = nil -- the environment that is shown, nil when the level has its own. arena: whose it is, preview: not saved
local levelEnvironment = nil -- what the level had before the first arena changed it
local snowObject = nil
local arenaData = {} -- arenas.json as the server sent it, by arena name
local levelNightWindow = nil -- the level's own night window while an arena has set its lights on or off

-- The environment for an arena: its theme, with what arenas.json sets for it on top. arenaData is the arena's entry.
function M.forArena(arena, data)
	local override = type(data) == "table" and type(data.environment) == "table" and data.environment or {}
	local theme = M.THEMES[override.theme] and override.theme or M.ARENA_THEMES[arena] or "day"
	local environment = {theme = theme}
	for key, value in pairs(M.THEMES[theme]) do environment[key] = value end
	for _, key in ipairs({"time", "fog", "clouds"}) do
		if tonumber(override[key]) then environment[key] = tonumber(override[key]) end
	end
	if type(override.snow) == "boolean" then environment.snow = override.snow end
	if override.lights == "auto" or M.LIGHT_WINDOWS[override.lights] then environment.lights = override.lights end
	environment.arena = arena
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

local NIGHT_FIELDS = {start = "nightLightsNightStart", ["end"] = "nightLightsNightEnd"}
local function setLights(lights) -- "on" or "off" sets the night window of the level, anything else puts its own back
	local info = scenetree.theLevelInfo
	if not info or not info.setDynDataFieldbyName or not info.getDynDataFieldbyName then return end
	local window = M.LIGHT_WINDOWS[lights]
	if window then
		if not levelNightWindow then
			levelNightWindow = {}
			for key, field in pairs(NIGHT_FIELDS) do levelNightWindow[key] = tostring(info:getDynDataFieldbyName(field, 0) or "") end
		end
		for key, field in pairs(NIGHT_FIELDS) do info:setDynDataFieldbyName(field, 0, window[key]) end
	elseif levelNightWindow then
		for key, field in pairs(NIGHT_FIELDS) do info:setDynDataFieldbyName(field, 0, levelNightWindow[key]) end
		levelNightWindow = nil
	end
end

local function set(environment)
	setLights(environment.lights) -- before the time, which switches the lights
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

function M.apply(environment) -- shows this environment, the level's own comes back with restore
	if not levelEnvironment then levelEnvironment = readLevelEnvironment() end
	current = environment
	M.reapply()
end

function M.applyArena(arena, data) -- data: the arena's entry of arenas.json, by default the one the server sent
	if data == nil then data = arenaData[arena] end
	M.apply(M.forArena(arena, data))
	log('I', logTag, "Arena " .. tostring(arena) .. " gets the " .. current.theme .. " environment")
end

local function isDark(time)
	time = (tonumber(time) or 0) % 1
	return time > DARK_FROM and time < DARK_TO
end

-- The environment a picture of an arena is taken in: the same, except at night, which becomes dusk with the lights on
-- (unless the arena has them off).
function M.forPicture(environment)
	local picture = {}
	for key, value in pairs(environment) do picture[key] = value end
	if isDark(environment.time) then
		picture.time = PICTURE_DUSK
		picture.fog = math.min(tonumber(environment.fog) or 0, PICTURE_MAX_FOG)
		if picture.lights ~= "off" then picture.lights = "on" end
		picture.relit = true
	end
	return picture
end

-- Shows the arena's saved environment as forPicture changes it. True when it did, the camera then needs longer to adjust
-- to the light. keep() or restore() bring back the real one.
function M.applyForPicture(arena)
	local picture = M.forPicture(M.forArena(arena, arenaData[arena]))
	picture.preview = true -- not replaced when the server sends the arenas during the picture
	M.apply(picture)
	return picture.relit == true
end

function M.setArenaData(data) -- the server sent arenas.json, which may have a new environment for the arena that is shown
	arenaData = type(data) == "table" and data or {}
	if current and current.arena and not current.preview then M.applyArena(current.arena) end
end

-- Remembers what is shown and returns a function that shows it again, for pictures that need another environment.
function M.keep()
	local kept = current
	return function()
		if kept then M.apply(kept) else M.restore() end
	end
end

local function decode(text)
	local ok, value = pcall(jsonDecode, text)
	return ok and type(value) == "table" and value or nil
end

-- The admin menu shows how an environment looks: {theme, time, fog, clouds, snow} as JSON. Not saved, the arena that
-- is shown keeps it until stopPreview, or until it is removed.
function M.preview(json)
	local values = decode(json)
	if not values then return end
	local environment = M.forArena(nil, {environment = values})
	environment.arena = current and current.arena
	environment.preview = true
	M.apply(environment)
end

function M.stopPreview() -- back to the saved environment of the arena that is shown
	if current and current.arena then M.applyArena(current.arena) elseif current then M.restore() end
end

-- Saves an arena's environment on the server: what differs from the arena's theme as JSON, or "null" to go back to it.
function M.save(arena, json)
	if type(arena) ~= "string" or not arena:match("^[%w_%-]+$") then return end
	local values = decode(json)
	if values and next(values) == nil then values = nil end
	if TriggerServerEvent then TriggerServerEvent("sumoSaveArenaEnvironment", jsonEncode({arena = arena, environment = values or false})) end
end

function M.restore() -- the arena is gone, back to what the level had
	removeSnow()
	setLights(nil)
	current = nil
	if not levelEnvironment then return end
	set(levelEnvironment)
	levelEnvironment = nil
end

function M.getCurrent() -- the arena's environment, or nil when the level has its own
	return current
end

function M.onClientEndMission() -- the level and the snow in it are gone, the next level has its own environment
	current, levelEnvironment, snowObject, levelNightWindow = nil, nil, nil, nil
end

function M.onExtensionUnloaded()
	M.restore()
end

return M
