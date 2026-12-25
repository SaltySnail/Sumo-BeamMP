-- Locking the total scores at the end of an event. Runs Server/Sumo/Sumo.lua with a fake BeamMP API, the scores and the
-- lock are kept in memory. Run from the repository root with Neovim: nvim -l tests/lockScores_test.lua
local realOpen = io.open
local source = realOpen("Server/Sumo/Sumo.lua", "r"):read("*a"):gsub("return M%s*$", "") .. [[

function testRound(roundPlayers, winner)
	gameState = {players = roundPlayers, gameRunning = true, time = 20}
	alivePlayers = {winner}
	sumoGameEnd("last alive")
end
]]
local files, events, chat, players, dbScores, dbWrites, failWrites
print = function() end
local env = {}
os.getenv = function(name) return env[name] end
os.execute = function() end
os.remove = function(path) files[path:match("[^/]+$")] = nil return true end
io.open = function(path, mode)
	local name = path:match("[^/]+$")
	if mode and mode:find("w") then
		if failWrites then return nil end
		files[name] = ""
		return {write = function(_, text) files[name] = files[name] .. text end, close = function() end}
	end
	if not files[name] then return nil end
	return {read = function() return files[name] end, close = function() end}
end
Util = {JsonEncode = vim.json.encode, JsonPrettify = function(s) return s end, JsonMinify = function(s) return s end,
	JsonDecode = function(s) return vim.json.decode(s, {luanil = {object = true, array = true}}) end}
FS = setmetatable({}, {__index = function() return function() return false end end})
MP = setmetatable({
	TriggerClientEvent = function(id, name, data) table.insert(events, {id = id, name = name, data = data}) end,
	SendChatMessage = function(id, text) table.insert(chat, text) end,
	GetPlayers = function() return players end, GetPlayerName = function(id) return players[id] or "" end,
	GetPlayerCount = function() return 2 end, IsPlayerConnected = function(id) return players[id] ~= nil end,
}, {__index = function() return function() end end})
package.preload.mariadb = function()
	return {connect_to_db = function() end, execute_query = function(query, a, b)
		if query:find("^SELECT") then
			local rows = {}
			for name, score in pairs(dbScores) do table.insert(rows, {playername = name, score = score}) end
			return rows
		end
		dbWrites = dbWrites + 1
		if query:find("^INSERT") then dbScores[a] = 0 else dbScores[b] = a end
	end}
end

local function startServer()
	events, chat, players = {}, {}, {[0] = "Anna", [1] = "Bob"}
	for _, file in ipairs(vim.fn.glob("Server/Sumo/*.lua", true, true)) do
		if vim.fn.fnamemodify(file, ":t") ~= "Sumo.lua" then dofile(file) end
	end
	assert(loadstring(source, "@Sumo.lua"))()
	onInit()
end
local function newServer(scores)
	files = {["settings.json"] = '{"admins": ["Anna"], "chatCommands": true}', ["scores.json"] = vim.json.encode(scores)}
	startServer()
end
local function last(name)
	for i = #events, 1, -1 do if events[i].name == name then return vim.json.decode(events[i].data), events[i].id end end
end
local function round(winner, others)
	local roundPlayers = {[winner] = {}}
	for _, name in ipairs(others) do roundPlayers[name] = {} end
	testRound(roundPlayers, winner)
	return last("onSumoShowScoreboard")
end
local function onBoard(board, name)
	for _, p in ipairs(board.players) do if p.name == name then return p end end
end
local function saved() return vim.json.decode(files["scores.json"]) end
local function same(actual, expected, what)
	assert(vim.deep_equal(actual, expected), what .. ": " .. vim.inspect(actual))
end

-- unlocked: points are added like always
newServer({Anna = 5})
local board = round("Anna", {"Bob"})
same(saved(), {Anna = 6, Bob = 0}, "a normal round counts")
assert(not board.scoresLocked)

-- only admins can lock
sumo({playerID = 1}, "scores lock")
round("Anna", {"Bob"})
same(saved(), {Anna = 7, Bob = 0}, "Bob can't lock the scores")

-- locked: the round (also one that was running already) is played but not added
sumo({playerID = 0}, "scores lock")
local news, to = last("sumoNews")
assert(to == -1 and news.text:find("locked"), "everyone hears about it")
board = round("Bob", {"Anna", "Newbie"})
same(saved(), {Anna = 7, Bob = 0}, "locked totals don't change, new players are not added")
assert(board.scoresLocked == true)
same({onBoard(board, "Bob").roundScore, onBoard(board, "Bob").totalScore, onBoard(board, "Bob").isRoundWinner}, {1, 0, true}, "scoreboard")
assert(onBoard(board, "Newbie").totalScore == 0)
same(last("setSumoCrowns").scores, {Anna = 7, Bob = 0}, "crowns stay with the locked totals")
assert(files["scores.lock"] == nil, "the file lock of scores.json is not left behind")

-- the menu knows, and gets the new state right after the command
requestSumoAdminScores(0)
assert(last("setSumoAdminScores").locked == true)

-- a restart keeps the lock
startServer()
round("Bob", {"Anna"})
same(saved(), {Anna = 7, Bob = 0}, "still locked after a restart")

-- unlocking continues from the locked totals
events = {}
sumoAdminCommand(0, "scores unlock")
assert(last("setSumoAdminScores").locked == false, "the open Scores tab updates right away")
round("Bob", {"Anna"})
same(saved(), {Anna = 7, Bob = 1}, "counts again, dropped rounds are not added")

-- locking twice or unlocking twice is not announced again
events = {}
sumo({playerID = 0}, "scores unlock")
assert(not last("sumoNews"))

-- a lock that can't be saved is reported and not announced
failWrites, events = true, {}
sumo({playerID = 0}, "scores lock")
failWrites = false
assert(not last("sumoNews") and last("sumoNotify").kind == "error", "write error")

-- an unreadable lock file counts as locked, and can be unlocked
files["scoresLock.json"] = "{oops"
round("Bob", {"Anna"})
same(saved(), {Anna = 7, Bob = 1}, "unreadable means locked")
sumo({playerID = 0}, "scores unlock")
round("Bob", {"Anna"})
same(saved(), {Anna = 7, Bob = 2}, "unlocked again")

-- the database is not written either
env = {SUMO_USE_DB = "true"}
dbScores, dbWrites = {Anna = 5}, 0
newServer({})
sumo({playerID = 0}, "scores lock")
board = round("Anna", {"Newbie"})
assert(dbWrites == 0 and onBoard(board, "Anna").totalScore == 5, "database locked")
sumo({playerID = 0}, "scores unlock")
round("Anna", {"Newbie"})
same(dbScores, {Anna = 6, Newbie = 0}, "database counts again")

io.write("lockScores: all passed\n")
