-- Tests for the names of the arenas as players see them: Server/Sumo/SumoArenaNames.lua (also the client extension),
-- how Server/Sumo/Sumo.lua uses them and the names in Server/Sumo/Data/arenas.json. Run from the repository root:
--   nvim -l tests/arenaNames_test.lua
local function equal(actual, expected, what)
	if actual ~= expected then error(what .. ": expected " .. tostring(expected) .. ", got " .. tostring(actual), 2) end
end

local realOpen = io.open -- the server tests below replace it
local function readFile(path)
	local file = assert(realOpen(path, "rb"))
	local contents = file:read("*a")
	file:close()
	return contents
end

-- the client extension is the same file
equal(readFile("Client/lua/ge/extensions/SumoArenaNames.lua"), readFile("Server/Sumo/SumoArenaNames.lua"), "client and server copies")
assert(readFile("Client/scripts/Sumo/modScript.lua"):find("load%('SumoArenaNames'%).-load%('Sumo'%)"), "loaded before Sumo")

dofile("Server/Sumo/SumoArenaNames.lua")
local N = SumoArenaNames

-- the key in words
equal(N.split("WreckingYard"), "Wrecking Yard", "two words")
equal(N.split("JackOLantern"), "Jack O Lantern", "one letter word")
equal(N.split("GridSlanted"), "Grid Slanted", "plain")
equal(N.split("Grid"), "Grid", "one word")
equal(N.split("my_arena-2b"), "my arena 2 b", "underscores, dashes and numbers")
equal(N.split("ABCArena"), "ABC Arena", "capitals")
equal(N.split(nil), "", "nothing")

-- typed names
equal(N.clean("  Kraken \t Bay \n"), "Kraken Bay", "spaces")
equal(N.clean("   "), nil, "only spaces")
equal(N.clean(""), nil, "empty")
equal(N.clean(5), nil, "not text")
equal(N.clean(string.rep("a", 60)), string.rep("a", N.MAX_LENGTH), "too long")
equal(N.clean(string.rep("a", 39) .. "é"), string.rep("a", 39), "no half letters") -- é is two bytes, the 41st is cut
equal(N.clean("Café"), "Café", "letters of other languages")

-- the name of an arena
equal(N.get("WreckingYard", {name = "Scrapyard", goals = {}}), "Scrapyard", "own name")
equal(N.get("WreckingYard", {goals = {}}), "Wrecking Yard", "old arenas.json")
equal(N.get("WreckingYard", {name = "  "}), "Wrecking Yard", "empty name")
equal(N.get("WreckingYard", {name = {}}), "Wrecking Yard", "broken name")
equal(N.get("WreckingYard", nil), "Wrecking Yard", "no entry")
local all = N.all({A = {name = "Apple"}, BigB = {}})
equal(all.A, "Apple", "all: named")
equal(all.BigB, "Big B", "all: unnamed")
equal(next(N.all(nil)), nil, "all: no arenas")
N.save("A", "B") -- only the client's game can send it, here it does nothing

-- every arena of the repository has a name of its own, and no two look the same
do
	local arenas = vim.json.decode(readFile("Server/Sumo/Data/arenas.json"))
	local list = vim.json.decode(readFile("tools/arenaNames/names.json"))
	local seen = {}
	for key, entry in pairs(arenas) do
		assert(type(entry.name) == "string", key .. " has no name")
		equal(N.clean(entry.name), entry.name, key .. "'s name is clean")
		equal(list[key], entry.name, key .. " in tools/arenaNames/names.json")
		assert(entry.name:find(" ") or not entry.name:find("%l%u"), key .. ": " .. entry.name .. " has no spaces")
		assert(not seen[entry.name:lower()], entry.name .. " is used twice")
		seen[entry.name:lower()] = true
	end
end

-- Sumo.lua: the vote, the news, the admin menu and saving a name -----------------------------------------------------
local function copy(value)
	if type(value) ~= "table" then return value end
	local result = {}
	for k, v in pairs(value) do result[k] = copy(v) end
	return result
end
local events = {}
local encoded = {} -- "JSON": every encoded table is remembered under a number, the text is that number
local function encode(data) table.insert(encoded, copy(data)) return "json" .. #encoded end
local function decode(text) local n = type(text) == "string" and tonumber(text:match("^json(%d+)$")) return n and copy(encoded[n]) or nil end
local function arena(name)
	return {name = name, goals = {{x = 1, y = 0, z = 0}}, spawnLocations = {{x = 1}, {x = 2}}}
end
local files = {
	["settings.json"] = {chatCommands = true, admins = {"Admin"}, randomVehicles = false, autoStart = true, arenaVoting = true},
	["allowedConfigs.json"] = {Mini = {"a.pc"}},
	["arenas.json"] = {WreckingYard = arena("Scrapyard"), PirateCove = arena(nil), FerryCrossing = arena("Kraken Bay")},
}
Util = {
	JsonEncode = encode, JsonDecode = decode,
	JsonPrettify = function(text) return text end, JsonMinify = function(text) return text end,
}
for name, data in pairs(files) do files[name] = encode(data) end
local function savedArenas() return decode(files["arenas.json"]) end
local players = {[0] = "Admin", [1] = "Guest"}
MP = {
	GetPlayers = function() return players end,
	GetPlayerCount = function() return 2 end,
	GetPlayerName = function(id) return players[id] end,
	IsPlayerConnected = function(id) return players[id] ~= nil end,
	GetPlayerVehicles = function() return {} end,
	SendChatMessage = function() end,
	TriggerClientEvent = function(id, name, data) table.insert(events, {id = id, name = name, data = decode(data) or data}) end,
}
MP.TriggerClientEventJson = MP.TriggerClientEvent
io.open = function(path, mode)
	path = path:gsub("^Resources/Server/Sumo/Data/", "")
	if mode == "w" then return {write = function(_, data) files[path] = data end, close = function() end} end
	if not files[path] then return nil end
	return {read = function() return files[path] end, close = function() end}
end
os.remove = function(path)
	files[path:gsub("^Resources/Server/Sumo/Data/", "")] = nil
	return true
end
local realPrint = print
print = function() end
for _, file in ipairs(vim.fn.glob("Server/Sumo/*.lua", true, true)) do -- BeamMP loads every file of the plugin
	if vim.fn.fnamemodify(file, ":t") ~= "Sumo.lua" then dofile(file) end
end
dofile("Server/Sumo/Sumo.lua")
loadSettings()
loadSumoArenas()

local function last(name)
	for i = #events, 1, -1 do
		if events[i].name == name then return events[i] end
	end
end
local function news() -- every line shown to everyone
	local lines = {}
	for _, event in ipairs(events) do
		if event.id == -1 and type(event.data) == "string" then table.insert(lines, event.data) end
		if event.id == -1 and type(event.data) == "table" and event.data.text then table.insert(lines, event.data.text) end
	end
	return table.concat(lines, "\n")
end

do -- the vote shows the names, the options stay keys
	equal(sumoArenaTitle("WreckingYard"), "Scrapyard", "own name")
	equal(sumoArenaTitle("PirateCove"), "Pirate Cove", "without a name")
	equal(sumoArenaTitle("Nowhere"), "Nowhere", "unknown arena")
	events = {}
	assert(startSumoArenaVote(), "the vote starts")
	local stage = last("setSumoStage").data
	assert(#stage.options >= 2, "options")
	for i, option in ipairs(stage.options) do
		assert(files["arenas.json"] and savedArenas()[option], "options are keys: " .. option)
		equal(stage.optionNames[i], sumoArenaTitle(option), "name of option " .. i)
	end
	sumoVoteArena(0, "1")
	local winner = stage.options[1]
	events = {}
	for _ = 1, 40 do sumoTimer() end -- the vote ends
	local text = news()
	assert(text:find(sumoArenaTitle(winner), 1, true), "the news names the winner: " .. text)
	if sumoArenaTitle(winner) ~= winner then assert(not text:find(winner .. " won", 1, true), "not by its key") end
end

do -- the admin menu gets every name
	events = {}
	requestSumoAdminState(0)
	local state = last("setSumoAdminState").data
	equal(state.arenaTitles.WreckingYard, "Scrapyard", "admin: own name")
	equal(state.arenaTitles.PirateCove, "Pirate Cove", "admin: key in words")
end

do -- saving a name from the arena editor
	sumoSaveArenaName(1, encode({arena = "PirateCove", name = "Skull Island"}))
	equal(savedArenas().PirateCove.name, nil, "only admins name arenas")
	events = {}
	sumoSaveArenaName(0, encode({arena = "PirateCove", name = "  Skull   Island "}))
	equal(savedArenas().PirateCove.name, "Skull Island", "saved, cleaned")
	equal(#savedArenas().PirateCove.spawnLocations, 2, "the rest of the arena is kept")
	equal(savedArenas().WreckingYard.name, "Scrapyard", "other arenas are kept")
	equal(sumoArenaTitle("PirateCove"), "Skull Island", "used right away")
	assert(last("setSumoArenasData"), "everyone gets the new arenas")
	equal(last("setSumoAdminState").data.arenaTitles.PirateCove, "Skull Island", "the admin menu shows it")
	sumoSaveArena(0, encode({name = "PirateCove", goals = {{x = 9}}, spawnLocations = {{x = 9}}}))
	equal(savedArenas().PirateCove.name, "Skull Island", "saving goals and spawns keeps the name")
	equal(#savedArenas().PirateCove.goals, 1, "and saves the goals")
	sumoSaveArenaName(0, encode({arena = "PirateCove", name = ""}))
	equal(savedArenas().PirateCove.name, nil, "an empty name removes it")
	equal(sumoArenaTitle("PirateCove"), "Pirate Cove", "back to the key in words")
	sumoSaveArenaName(0, encode({arena = "Nowhere", name = "X"}))
	equal(savedArenas().Nowhere, nil, "unknown arenas are not created")
	sumoSaveArenaName(0, "not json")
end

do -- the vehicle selection shows the name of the arena
	setSumoStage("idle")
	events = {}
	setSumoStage("vehicleSelect", {arena = "FerryCrossing", arenaName = sumoArenaTitle("FerryCrossing")})
	equal(last("setSumoStage").data.arenaName, "Kraken Bay", "vehicle selection")
	local source = readFile("Server/Sumo/Sumo.lua")
	assert(source:find("arenaName = sumoArenaTitle%(arena%)"), "startSumoVehicleSelect sends the name")
end

do -- the client shows the names in the ctrl+s menu, the spectator bar and the admin menu
	local source = readFile("Client/lua/ge/extensions/Sumo.lua")
	local _, uses = source:gsub("SumoArenaNames%.get%(", "")
	equal(uses, 3, "Sumo.lua asks SumoArenaNames for names")
	assert(readFile("Client/ui/modules/apps/SumoStages/app.js"):find("opt.title", 1, true), "vote cards")
	assert(readFile("Client/ui/modules/apps/SumoMenu/app.js"):find("s.arenaName", 1, true), "ctrl+s menu")
	assert(readFile("Client/ui/modules/apps/SumoAdmin/app.js"):find("SumoArenaNames.save(", 1, true), "arena editor")
end

print = realPrint
print("arenaNames: all tests passed")
