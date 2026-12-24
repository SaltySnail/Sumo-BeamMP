-- Tests for the arena lights in Client/lua/ge/extensions/Sumo.lua: the game only switches lights at night that have the
-- nightLight field and a name of their own, and only notices lights that appeared after the level loaded when it's told to look.
-- Run from the repository root with LuaJIT (what the game uses), for example with Neovim:
--   nvim -l tests/nightLights_test.lua
local anything = {} -- stands in for everything of the game this test doesn't look at
setmetatable(anything, {
	__index = function() return anything end, __newindex = function() end, __call = function() return anything end,
	__concat = function() return "" end,
})
local written, steps = nil, {}
be = setmetatable({}, {__index = function() return function() end end})
jsonDecode = function(data) return data end
writeFile = function(_, text) written = text; return true end
spawnPrefab = function() table.insert(steps, "spawn") end
core_environment = {setGravity = function() end, refreshnightLightsObjects = function() table.insert(steps, "refresh") end}
extensions = setmetatable({getLoadedExtensionsNames = function() return {} end}, {__index = function() return anything end})
package.loaded.socket = {gettime = function() return 1000 end}
setmetatable(_G, {__index = function(_, name)
	if name == "MPGameNetwork" or name == "TriggerServerEvent" or name == "editor" or name:match("^sumoAdminOn") then return nil end
	return anything
end})
local realPrint = print
print = function() end
local S = dofile("Client/lua/ge/extensions/Sumo.lua")

local floor = '{"class":"TSStatic","__parent":"SimGroup_","shapeName":"/art/PointLight.dae"}'
S.spawnSumoObstacles({arena = "Test", prefab = table.concat({
	floor,
	'{"class":"PointLight","__parent":"SimGroup_","radius":40}',
	'{"name":"PointLight_1","class":"PointLight","__parent":"SimGroup_"}',
	'{"class": "SpotLight", "nightLight": "1", "name": "PointLight_1"}',
	'{"class":"PointLight","nightLight":"0"}',
}, "\r\n") .. "\r\n"})

local lines, names = {}, {}
for line in written:gmatch("[^\r\n]+") do table.insert(lines, line) end
assert(#lines == 5, "every object is still there, got " .. #lines)
assert(lines[1] == floor, "other objects are left alone")
for i = 2, 5 do
	local _, fields = lines[i]:gsub('"nightLight"', "")
	assert(fields == 1, "nightLight once in " .. lines[i])
	local name, count = lines[i]:match('"name"%s*:%s*"([^"]+)"'), select(2, lines[i]:gsub('"name"', ""))
	assert(name and count == 1, "one name in " .. lines[i])
	assert(name ~= "PointLight_1" and not names[name], "a name nothing else has: " .. name)
	names[name] = true
	assert(lines[i]:match("^{.*}$") and not lines[i]:find(",,") and not lines[i]:find("{,") and not lines[i]:find(",%s*}"), "still valid: " .. lines[i])
end
assert(lines[2]:find('"nightLight":"1"', 1, true) and lines[2]:find('"radius":40', 1, true), "lights become night lights and keep their fields")
assert(lines[5]:find('"nightLight":"0"', 1, true), "a light can opt out")
assert(table.concat(steps, " ") == "spawn refresh", "the game looks for lights after they spawned, got " .. table.concat(steps, " "))

local first = written
S.spawnSumoObstacles({arena = "Test", prefab = '{"class":"PointLight"}'})
assert(not names[written:match('"name":"([^"]+)"')], "new names every time, the old arena may still be disappearing")

core_environment.refreshnightLightsObjects = nil
S.spawnSumoObstacles({arena = "Test", prefab = floor}) -- game versions without night lights still get their arena
realPrint("night lights: ok")
