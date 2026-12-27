-- Tests for the weather and time of day of the arenas, Client/lua/ge/extensions/SumoEnvironment.lua, and how
-- Client/lua/ge/extensions/Sumo.lua applies it when an arena spawns and puts the level's own back when it's removed.
-- Run from the repository root with LuaJIT (what the game uses), for example with Neovim:
--   nvim -l tests/arenaEnvironment_test.lua
local realPrint = print

-- the game, as far as SumoEnvironment uses it
local env, objects, hasSnowDatablock
local levelInfo = {fields = {}, order = {}} -- the level's LevelInfo, its night window and what was set in which order
local function resetGame()
	env = {time = 0.3, play = true, fog = 0.004, clouds = 0.6}
	objects = {}
	hasSnowDatablock = true
end
resetGame()
core_environment = {
	getTimeOfDay = function() return {time = env.time, play = env.play, dayLength = 1800} end,
	setTimeOfDay = function(t)
		table.insert(levelInfo.order, "time")
		if t.time ~= nil then env.time = t.time end
		if t.play ~= nil then env.play = t.play end
	end,
	getFogDensity = function() return env.fog end,
	setFogDensity = function(fog) env.fog = fog end,
	getCloudCover = function() return env.clouds end,
	setCloudCover = function(clouds) env.clouds = clouds end,
}
createObject = function(class)
	local object = {class = class, fields = {}, deleted = false}
	function object:setField(name, _, value) self.fields[name] = value end
	function object:registerObject(name) self.name = name end
	function object:delete() self.deleted = true end
	table.insert(objects, object)
	return object
end
function levelInfo:getDynDataFieldbyName(name) return self.fields[name] or "" end
function levelInfo:setDynDataFieldbyName(name, _, value) self.fields[name] = value table.insert(self.order, name) end
scenetree = {
	theLevelInfo = levelInfo,
	findObject = function(name) return name == "Snow_menu" and hasSnowDatablock or nil end,
	MissionCleanup = {addObject = function(_, object) object.inLevel = true end},
}
log = function() end

local E = dofile("Client/lua/ge/extensions/SumoEnvironment.lua")

local function snowing() -- the snow objects that are still there
	local count = 0
	for _, object in ipairs(objects) do
		if object.class == "Precipitation" and not object.deleted then
			assert(object.fields.dataBlock == "Snow_menu", "snow, not rain")
			assert(object.inLevel and object.name == "sumoArenaSnow", "the snow belongs to the level and has a name")
			count = count + 1
		end
	end
	return count
end

-- the arena groups
for _, name in ipairs({"Christmas", "GingerbreadVillage", "SnowGlobe", "ToyExpress", "IceRink", "YuleLog", "NorthPole",
	"SpiralTree", "ChristmasWreath", "ChristmasPeak", "ChristmasSleighs", "ChristmasCrater", "ChristmasSnowflake",
	"ChristmasTree", "ChristmasCanyon"}) do
	local e = E.forArena(name)
	assert(e.theme == "christmas" and e.snow and e.fog > 0.005, name .. " has snow and fog")
end
for _, name in ipairs({"JackOLantern", "WitchCauldron", "Graveyard", "SpiderWeb", "HauntedBallroom", "BoneSerpent",
	"MadLab", "CreepyCarnival"}) do
	local e = E.forArena(name)
	assert(e.theme == "spooky" and e.time == 0.5 and e.fog > 0.005 and not e.snow, name .. " is a foggy night")
end
for _, name in ipairs({"StarCarrier", "ShuttleLaunch", "RingStation", "Shipyard", "MoonBase", "AsteroidBelt", "EventHorizon", "MoonlitFountain"}) do
	local e = E.forArena(name)
	assert(e.theme == "night" and e.time == 0.5 and not e.snow, name .. " is at night")
end
for _, name in ipairs({"CastleIslands", "Grid", "Platforms", "Star", "CloudTemple", "SomethingNew"}) do
	local e = E.forArena(name)
	assert(e.theme == "day" and (e.time < 0.2 or e.time > 0.8) and e.clouds < 0.5 and not e.snow, name .. " is sunny")
end
for theme, values in pairs(E.THEMES) do
	assert(values.time and values.fog and values.clouds and values.snow ~= nil, theme .. " sets everything, so arenas don't keep the last one's")
end
for arena, theme in pairs(E.ARENA_THEMES) do assert(E.THEMES[theme], arena .. " has a theme that exists") end

-- arenas.json can change an arena
local e = E.forArena("Grid", {goals = {}, environment = {theme = "spooky", fog = 0.03, snow = true}})
assert(e.theme == "spooky" and e.fog == 0.03 and e.snow == true and e.time == 0.5, "an arena picks a theme and changes values")
e = E.forArena("Christmas", {environment = {theme = "nope", time = "0.25", snow = "yes"}})
assert(e.theme == "christmas" and e.time == 0.25 and e.snow == true, "an unknown theme and wrong values are ignored")
assert(E.forArena("Christmas", {environment = {snow = false}}).snow == false, "snow can be switched off")

-- applying and restoring
E.applyArena("Christmas")
assert(env.time == E.THEMES.christmas.time and env.fog == E.THEMES.christmas.fog and env.clouds == 1, "Christmas weather")
assert(env.play == false, "the time stands still during the round")
assert(snowing() == 1, "it snows")
assert(E.getCurrent().theme == "christmas", "the current environment can be read")

E.restore() -- what Sumo.lua does before the next arena spawns
E.applyArena("Graveyard")
assert(snowing() == 0, "the snow stops on another arena")
assert(env.time == 0.5 and env.fog == E.THEMES.spooky.fog, "Graveyard weather")

E.applyArena("MoonBase") -- even without a restore in between
E.restore()
assert(env.time == 0.3 and env.play == true and env.fog == 0.004 and env.clouds == 0.6, "the level gets its own environment back, not an arena's")
assert(E.getCurrent() == nil, "no arena environment after the arena is gone")
E.restore()
assert(env.time == 0.3, "restoring twice changes nothing")

-- applying again, for a later lock on the environment
E.applyArena("SnowGlobe")
env.time, env.fog = 0.6, 0
local before = #objects
E.reapply()
assert(env.time == E.THEMES.christmas.time and env.fog == E.THEMES.christmas.fog, "reapply puts the arena's environment back")
assert(#objects == before and snowing() == 1, "reapply doesn't add more snow")
E.restore()
env.time = 0.6 -- the player changed it
E.reapply()
assert(env.time == 0.6,"reapply does nothing when no arena is shown")

-- a new level
E.applyArena("Christmas")
E.onClientEndMission()
resetGame()
env.time = 0.9
E.applyArena("Grid")
E.restore()
assert(env.time == 0.9, "the new level's environment is kept, not the old level's")

-- a game without the snow datablock still gets the rest
resetGame()
hasSnowDatablock = false
E.applyArena("Christmas")
assert(snowing() == 0 and env.fog == E.THEMES.christmas.fog, "no snow, but the fog")
E.restore()

-- saved environments from the server, previews and saving in the admin menu
resetGame()
local json = {} -- "JSON" texts the test uses, and what they decode to
jsonDecode = function(text) if json[text] == "error" then error("bad json") end return json[text] end
jsonEncode = function(value) return value end
local sent = {}
TriggerServerEvent = function(name, data) table.insert(sent, {name = name, data = data}) end

E.setArenaData({Grid = {environment = {theme = "night"}}})
E.applyArena("Grid") -- like spawnSumoObstacles without data
assert(env.time == 0.5 and E.getCurrent().arena == "Grid", "the saved environment of the arena")
E.setArenaData({Grid = {environment = {snow = true}}}) -- an admin saved a new one
assert(env.time == E.THEMES.day.time and snowing() == 1, "a saved environment shows right away on the arena that is shown")

json.foggy = {theme = "spooky", fog = 0.04, snow = false}
E.preview("foggy")
assert(env.fog == 0.04 and env.time == 0.5 and snowing() == 0, "the preview shows")
assert(E.getCurrent().preview and E.getCurrent().arena == "Grid", "a preview of the shown arena")
E.setArenaData({Grid = {environment = {snow = true}}, Star = {}}) -- someone saves something else
assert(env.fog == 0.04, "a preview isn't replaced while the admin is editing")
local back = E.keep()
E.applyArena("Grid")
assert(snowing() == 1, "a picture in the saved environment")
back()
assert(env.fog == 0.04 and E.getCurrent().preview, "the preview comes back after the picture")
E.stopPreview()
assert(env.time == E.THEMES.day.time and snowing() == 1 and not E.getCurrent().preview, "stopping the preview shows what is saved")
E.preview("nothing known") -- not JSON
E.preview("error")
assert(not E.getCurrent().preview, "broken previews are ignored")
back = E.keep()
E.restore()
assert(env.time == 0.3 and snowing() == 0, "the level's own for a car picture")
back()
assert(E.getCurrent().arena == "Grid" and snowing() == 1, "and the arena's again after it")
E.restore()
json.foggy.arena = nil
E.preview("foggy") -- no arena shown
E.stopPreview()
assert(E.getCurrent() == nil and env.time == 0.3 and env.fog == 0.004, "without an arena the preview goes back to the level")

json.own = {theme = "spooky", time = 0.4}
json.null = nil
json.empty = {}
E.save("Grid", "own")
E.save("Grid", "null")
E.save("Grid", "empty")
E.save("bad name!", "own")
assert(#sent == 3 and sent[1].name == "sumoSaveArenaEnvironment", "saving sends it to the server, got " .. #sent)
assert(sent[1].data.arena == "Grid" and sent[1].data.environment.theme == "spooky" and sent[1].data.environment.time == 0.4, "the arena's own values")
assert(sent[2].data.environment == false and sent[3].data.environment == false, "back to the theme")
E.setArenaData(nil)

-- pictures: night arenas at dusk with little fog and their lights on, everything else as it is
resetGame()
E.setArenaData({Grid = {}, Graveyard = {}, StarCarrier = {environment = {snow = true}}})
levelInfo.fields = {nightLightsNightStart = "0.3"} -- the level's own
assert(E.applyForPicture("Grid") == false, "day arenas need nothing special")
assert(env.time == E.THEMES.day.time and env.fog == E.THEMES.day.fog and levelInfo.fields.nightLightsNightEnd == nil, "a day arena as it is")
levelInfo.order = {}
assert(E.applyForPicture("Graveyard") == true, "a night arena is lit for its picture")
assert(env.time == 0.25 and env.fog <= 0.002 and env.clouds == E.THEMES.spooky.clouds, "at dusk with thin fog")
assert(levelInfo.fields.nightLightsNightStart == E.LIGHT_WINDOWS.on.start and levelInfo.fields.nightLightsNightEnd == E.LIGHT_WINDOWS.on["end"], "the lights burn at dusk")
assert(E.forPicture(E.forArena("Graveyard", {environment = {lights = "off"}})).lights == "off", "lights that are off stay off in the picture")
assert(levelInfo.order[1] ~= "time" and levelInfo.order[#levelInfo.order] == "time", "the window is widened before the time switches the lights")
assert(E.forPicture(E.forArena("StarCarrier", {environment = {snow = true}})).snow == true, "snow stays in the picture")
assert(E.forPicture(E.forArena("VolcanoClimb")).time == E.THEMES.sunset.time, "a sunset stays a sunset")
E.setArenaData({Grid = {}, Graveyard = {environment = {fog = 0.03}}})
assert(env.time == 0.25, "the picture isn't replaced when the arenas come in")
E.restore()
assert(env.time == 0.3 and env.fog == 0.004, "the level's own environment comes back")
assert(levelInfo.fields.nightLightsNightStart == "0.3" and levelInfo.fields.nightLightsNightEnd == "", "the level's own night window comes back")

E.applyArena("Graveyard") -- the arena of the round is shown
local real = {time = env.time, fog = env.fog, clouds = env.clouds}
back = E.keep()
E.applyForPicture("Graveyard")
back()
assert(env.time == real.time and env.fog == real.fog and env.clouds == real.clouds, "the arena's real weather comes back exactly")
assert(levelInfo.fields.nightLightsNightStart == "0.3", "and the night window")
E.restore()
E.setArenaData(nil)

-- the arena lights: on, off or at night ("auto"), with the night window of the level
local function inWindow(time) -- like the game's isNightTime, with the window that is set
	local start, stop = tonumber(levelInfo.fields.nightLightsNightStart), tonumber(levelInfo.fields.nightLightsNightEnd)
	if not start and not stop then return nil end -- the level's own, by the sun
	start, stop = start or 0.25, stop or 0.75
	time = time % 1
	if start == stop then return false end
	if start < stop then return time > start and time < stop end
	return time > start or time < stop
end
for _, time in ipairs({0, 0.08, 0.12, 0.25, 0.5, 0.75, 0.9, 0.99}) do
	levelInfo.fields = {nightLightsNightStart = E.LIGHT_WINDOWS.on.start, nightLightsNightEnd = E.LIGHT_WINDOWS.on["end"]}
	assert(inWindow(time) == true, "on burns at " .. time)
	levelInfo.fields = {nightLightsNightStart = E.LIGHT_WINDOWS.off.start, nightLightsNightEnd = E.LIGHT_WINDOWS.off["end"]}
	assert(inWindow(time) == false, "off is dark at " .. time)
end
resetGame()
levelInfo.fields = {}
assert(E.forArena("Christmas").lights == "on" and E.forArena("SnowGlobe").lights == "on", "the Christmas lights burn")
assert(E.forArena("Grid").lights == "auto" and E.forArena("Graveyard").lights == "auto", "other arenas light up at night")
assert(E.forArena("Grid", {environment = {lights = "on"}}).lights == "on", "an arena can switch its lights on")
assert(E.forArena("Christmas", {environment = {lights = "off"}}).lights == "off", "or off")
assert(E.forArena("Christmas", {environment = {lights = "bright"}}).lights == "on", "unknown values are ignored")
levelInfo.order = {}
E.applyArena("Christmas")
assert(inWindow(env.time) == true, "Christmas lights burn during the day")
assert(levelInfo.order[1] ~= "time" and levelInfo.order[#levelInfo.order] == "time", "the window is set before the time switches the lights")
E.applyArena("Grid", {environment = {lights = "off"}})
assert(inWindow(0.5) == false, "lights off")
E.applyArena("Graveyard")
assert(levelInfo.fields.nightLightsNightStart == "" and levelInfo.fields.nightLightsNightEnd == "", "auto gives the level its own window back")
E.applyArena("Christmas")
E.restore()
assert(inWindow(0) == nil, "the round ends: the level's own window")
levelInfo.fields = {nightLightsNightStart = "0.3", nightLightsNightEnd = "0.7"}
E.applyArena("Christmas")
E.applyArena("Grid", {environment = {lights = "off"}})
E.restore()
assert(levelInfo.fields.nightLightsNightStart == "0.3" and levelInfo.fields.nightLightsNightEnd == "0.7", "a level with its own window keeps it")
json.lit = {theme = "day", lights = "on"}
E.preview("lit")
assert(inWindow(env.time) == true, "the preview shows the lights")
E.stopPreview()
E.restore()

-- Sumo.lua applies it when obstacles spawn and restores it when they are removed
local anything = {}
setmetatable(anything, {
	__index = function() return anything end, __newindex = function() end, __call = function() return anything end,
	__concat = function() return "" end,
})
local steps = {}
be = setmetatable({}, {__index = function() return function() end end})
jsonDecode = function(data) return data end
writeFile = function() return true end
spawnPrefab = function() table.insert(steps, "spawn") end
core_environment = {setGravity = function() end, refreshnightLightsObjects = function() table.insert(steps, "lights") end}
SumoEnvironment = {
	applyArena = function(arena, data) table.insert(steps, "apply " .. arena .. " " .. tostring(data and data.marker)) end,
	restore = function() table.insert(steps, "restore") end,
	setArenaData = function(data) table.insert(steps, "data " .. tostring(data.Test.marker)) end,
}
extensions = setmetatable({getLoadedExtensionsNames = function() return {} end}, {__index = function() return anything end})
package.loaded.socket = {gettime = function() return 1000 end}
setmetatable(_G, {__index = function(_, name)
	if name == "MPGameNetwork" or name == "TriggerServerEvent" or name == "editor" or name:match("^sumoAdminOn") then return nil end
	return anything
end})
print = function() end
local S = dofile("Client/lua/ge/extensions/Sumo.lua")
S.setSumoArenasData({Test = {marker = "data"}})
S.spawnSumoObstacles({arena = "Test", prefab = '{"class":"TSStatic"}\n'})
assert(table.concat(steps, ", ") == "data data, restore, spawn, apply Test data, lights",
	"the old arena's environment goes, the new one comes before the lights are switched, got " .. table.concat(steps, ", "))
steps = {}
S.removeSumoObstacles()
assert(table.concat(steps, ", ") == "restore", "removing the arena restores the level's environment, got " .. table.concat(steps, ", "))
print = realPrint
print("arena environment: ok")
