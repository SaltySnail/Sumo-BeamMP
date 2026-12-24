-- Checks that the server keeps out of the chat, except to answer a typed command. Runs Server/Sumo/Sumo.lua with a
-- fake BeamMP API. Run from the repository root with any Lua: lua tests/messages_test.lua
-- (or: nvim -l tests/messages_test.lua). Nothing is written, files opened for writing are discarded.
local chat, events, players = {}, {}, {[0] = "Anna", [1] = "Bob"}
local vehicles = {[0] = {"car"}, [1] = {"car"}}
print = function() end
MP = setmetatable({
	SendChatMessage = function(id, text) table.insert(chat, {id = id, text = text}) end,
	TriggerClientEvent = function(id, name, data) table.insert(events, {id = id, name = name, data = data}) end,
	GetPlayers = function() return players end,
	GetPlayerName = function(id) return players[id] or "" end,
	GetPlayerCount = function() local n = 0 for _ in pairs(players) do n = n + 1 end return n end,
	GetPlayerVehicles = function(id) return vehicles[id] end,
	IsPlayerConnected = function(id) return players[id] ~= nil end,
}, {__index = function() return function() end end})
MP.TriggerClientEventJson = MP.TriggerClientEvent
Util = setmetatable({JsonEncode = function(v) return v end, JsonPrettify = function() return "" end, JsonMinify = function(v) return v end,
	JsonDecode = function() return {} end}, {__index = function() return function() end end})
FS = setmetatable({}, {__index = function() return function() return false end end})
local realOpen, realDofile = io.open, dofile
io.open = function(path, mode)
	if mode and mode:find("[wa]") then return {write = function() end, close = function() end} end
	return nil
end
local env = {SUMO_ADMIN_PASSWORD = "secret"}
os.getenv = function(name) return env[name] end
os.remove = function() end
os.rename = function() return true end
package.path = "Server/Sumo/?.lua;" .. package.path

for _, file in ipairs(vim.fn.glob("Server/Sumo/*.lua", true, true)) do -- BeamMP loads every file of the plugin
	if vim.fn.fnamemodify(file, ":t") ~= "Sumo.lua" then realDofile(file) end
end
local source = realOpen("Server/Sumo/Sumo.lua", "r"):read("*a")
-- the settings are locals of the script, so the test changes them from inside it
source = source .. [[

function testSetup(options)
	for key, value in pairs(options) do
		if key == "autoStart" then autoStart = value elseif key == "needed" then playersNeededForGame = value
		elseif key == "admins" then sumoAdmins = value elseif key == "scoring" then scoringSystem = value
		elseif key == "arenas" then arenaNames = value elseif key == "commands" then commandsAllowed = value end
	end
end
function testGameState() return gameState end
function testPlayers(list) gameState = {gameRunning = true, gameEnding = false, time = 50, players = list}; alivePlayers = {"Anna"} end
function testWaiting(names) randomVehicles = true; waitingForVehiclesToSpawn = true; waitingForVehicleOf = names end
]]
source = source:gsub("return M%s*(function testSetup)", "%1")
assert((loadstring or load)(source, "@Sumo.lua"))()

local function find(name, id)
	for _, e in ipairs(events) do if e.name == name and (id == nil or e.id == id) then return e.data end end
end
local function reset() chat, events = {}, {} end
local function silent(what) assert(#chat == 0, what .. " wrote to chat: " .. (chat[1] and chat[1].text or "")) end
testSetup({admins = {"Anna"}, arenas = {"Cliff"}, needed = 2, autoStart = true, scoring = true, commands = true})

-- between rounds
reset(); sumoTimer(); silent("waiting for the next round")
assert(find("setSumoStatus", -1).kind == "nextRound" and find("setSumoStatus").timeLeft == 29)
vehicles[1] = nil
reset(); sumoTimer(); silent("too few cars")
assert(find("setSumoStatus").kind == "players" and find("setSumoStatus").needed == 1)
players[1] = nil
reset(); sumoTimer(); silent("too few players")
assert(find("setSumoStatus") and find("setSumoStatus").needed == 1, "a lone player sees how many are needed")
players[1] = "Bob"; vehicles[1] = {"car"}
reset(); setSumoJoinNextRound(1, "true"); silent("signing up")

-- waiting for cars
testWaiting({Bob = true, Anna = true})
reset(); sumoTimer(); silent("waiting for cars")
assert(find("setSumoStatus").kind == "waiting" and table.concat(find("setSumoStatus").names, ",") == "Anna,Bob")

-- the end of a round, for every reason
for _, reason in ipairs({"time", "last alive", "manual", "nil"}) do
	for _, scoring in ipairs({true, false}) do
		testSetup({scoring = scoring})
		testPlayers({Anna = {}, Bob = {dead = true}})
		reset(); sumoGameEnd(reason); silent("ending by " .. reason)
		assert((find("onSumoShowScoreboard") ~= nil) == scoring)
		if reason == "last alive" and not scoring then assert(find("sumoNews").text == "Anna wins!") end
	end
end

-- typed commands answer in chat, to that player only; the admin menu and the rest use pop-ups
reset(); onChatMessage(0, "Anna", "/sumo teams true")
assert(#chat == 1 and chat[1].id == 0 and not find("sumoNotify"))
reset(); sumoAdminCommand(0, "teams true"); silent("the admin menu")
assert(find("sumoNotify", 0).kind == "info")
reset(); onChatMessage(1, "Bob", "/sumo stop")
assert(#chat == 1 and chat[1].id == 1, "not an admin")
reset(); onChatMessage(0, "Anna", "/sumo help"); assert(#chat > 10 and chat[1].id == 0)
reset(); sumoAdminCommand(1, "stop"); silent("a refused admin command")
assert(find("sumoNotify", 1).kind == "error")

io.write("messages_test: all passed\n")
