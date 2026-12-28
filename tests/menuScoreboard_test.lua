-- The scoreboard of the ctrl+s menu. The server part runs Server/Sumo/Sumo.lua with a fake BeamMP API (scores kept in
-- memory), the client part runs Client/lua/ge/extensions/SumoScores.lua with a fake game.
-- Run from the repository root with Neovim: nvim -l tests/menuScoreboard_test.lua
local realOpen, realPrint = io.open, print
local function same(actual, expected, what)
	assert(vim.deep_equal(actual, expected), what .. ": " .. vim.inspect(actual))
end

-- ============ Server ============
local source = realOpen("Server/Sumo/Sumo.lua", "r"):read("*a"):gsub("return M%s*$", "") .. [[

function testRound(roundPlayers, winner)
	gameState = {players = roundPlayers, gameRunning = true, time = 20}
	alivePlayers = {winner}
	sumoGameEnd("last alive")
end
]]
local files, events, players, registered
print = function() end
os.getenv = function() return nil end
os.execute = function() end
os.remove = function(path) files[path:match("[^/]+$")] = nil return true end
io.open = function(path, mode)
	local name = path:match("[^/]+$")
	if mode and mode:find("w") then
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
	RegisterEvent = function(event, handler) registered[event] = handler end,
	GetPlayers = function() return players end, GetPlayerName = function(id) return players[id] or "" end,
	GetPlayerCount = function() return 2 end, IsPlayerConnected = function(id) return players[id] ~= nil end,
}, {__index = function() return function() end end})

local function newServer(scores)
	events, players, registered = {}, {[0] = "Anna", [1] = "Bob"}, {}
	files = {["settings.json"] = '{"admins": ["Anna"], "chatCommands": true}', ["scores.json"] = vim.json.encode(scores)}
	for _, file in ipairs(vim.fn.glob("Server/Sumo/*.lua", true, true)) do
		if vim.fn.fnamemodify(file, ":t") ~= "Sumo.lua" then dofile(file) end
	end
	assert(loadstring(source, "@Sumo.lua"))()
	onInit()
end
local function last(name)
	for i = #events, 1, -1 do if events[i].name == name then return vim.json.decode(events[i].data), events[i].id end end
end
local function names(board)
	local list = {}
	for _, row in ipairs(board.rows) do table.insert(list, row.name .. "=" .. row.score .. (row.online and "" or " (off)")) end
	return list
end

newServer({Anna = 5, Ghost = 2})
assert(registered.requestSumoScoreboard == "requestSumoScoreboard", "clients can ask for it")

-- ranking: everyone online (new players with 0), highest first, equal scores by name
same(names({rows = sumoScoreboardRows({Bob = 3, Carl = 3, Anna = 9}, {"Anna", "Dave", "Bob"})}),
	{"Anna=9", "Bob=3", "Carl=3 (off)", "Dave=0"}, "rows")
-- a busy server sends at most 50 players who are not online, the best ones, but always everyone online
local many = {}
for i = 1, 80 do many["P" .. i] = i end
local rows = sumoScoreboardRows(many, {"Newbie", "P1"})
assert(#rows == 52, "50 offline + 2 online: " .. #rows)
assert(rows[1].name == "P80" and rows[#rows].name == "Newbie", "best first, the new player last")

-- a player joining gets it together with the crowns
events = {}
sendSumoCrowns(-1)
local board, to = last("setSumoScoreboard")
assert(to == -1)
same(names(board), {"Anna=5", "Ghost=2 (off)", "Bob=0"}, "sent with the crowns")
assert(board.locked == false and board.scoring == true)

-- after a round, everyone gets the new totals
events = {}
testRound({Anna = {}, Bob = {}}, "Bob")
same(names(last("setSumoScoreboard")), {"Anna=5", "Ghost=2 (off)", "Bob=1"}, "after a round")

-- a player who leaves is no longer online
sendSumoCrowns(-1, nil, "Bob")
same(names(last("setSumoScoreboard")), {"Anna=5", "Ghost=2 (off)", "Bob=1 (off)"}, "Bob left")

-- locking tells everyone right away, and locked rounds don't change the scoreboard
events = {}
sumo({playerID = 0}, "scores lock")
board, to = last("setSumoScoreboard")
assert(to == -1 and board.locked == true, "the lock is shown right away")
testRound({Anna = {}, Bob = {}}, "Anna")
board = last("setSumoScoreboard")
assert(board.locked == true)
same(names(board), {"Anna=5", "Ghost=2 (off)", "Bob=1"}, "locked scores stay as they are")

-- a client that missed it asks for it
events = {}
requestSumoScoreboard(1)
board, to = last("setSumoScoreboard")
assert(to == 1 and board.locked == true and #board.rows == 3, "sent on request")

print, io.open = realPrint, realOpen

-- ============ Client ============
local hooks, serverEvents, handlers = {}, {}, {}
guihooks = {trigger = function(name, data) table.insert(hooks, {name = name, data = data}) end}
MPConfig = {getNickname = function() return "Bob" end}
MPGameNetwork = {}
AddEventHandler = function(name, fn) handlers[name] = fn end
TriggerServerEvent = function(name, data) table.insert(serverEvents, name) end
jsonDecode = function(s) return vim.json.decode(s) end
local Scores = dofile("Client/lua/ge/extensions/SumoScores.lua")
assert(handlers.setSumoScoreboard == Scores.setSumoScoreboard, "listens to the server")
local function shown() return hooks[#hooks].name == "sumoScoreboardState" and hooks[#hooks].data end

-- the menu opens before the scores arrived: it asks the server once and shows "loading"
Scores.requestState()
Scores.requestState()
same(serverEvents, {"requestSumoScoreboard"}, "asks once")
assert(shown().loaded == false and #shown().rows == 0)

-- ranks (equal scores share one), your own row and the lock
handlers.setSumoScoreboard(vim.json.encode({locked = true, scoring = true, rows = {
	{name = "Anna", score = 9, online = true}, {name = "Carl", score = 4, online = false},
	{name = "Bob", score = 4, online = true}, {name = "Dave", score = 1, online = true}}}))
local state = shown()
assert(state.loaded and state.locked and state.scoring and state.me == "Bob" and state.myRank == 2)
local list = {}
for _, row in ipairs(state.rows) do
	table.insert(list, row.rank .. " " .. row.name .. " " .. row.score .. (row.me and " me" or "") .. (row.online and "" or " off"))
end
same(list, {"1 Anna 9", "2 Bob 4 me", "2 Carl 4 off", "4 Dave 1"}, "menu rows")

-- reopening the menu shows the same scores without asking again
Scores.requestState()
assert(#serverEvents == 1 and shown().myRank == 2)

-- broken data is ignored, an empty board is fine
handlers.setSumoScoreboard("{oops")
assert(shown().myRank == 2, "kept the last good scoreboard")
same(Scores.build({rows = {}}, "Bob"), {loaded = true, locked = false, scoring = true, me = "Bob", rows = {}}, "empty")

-- another server: forget the old scores and ask again
Scores.onClientEndMission()
Scores.requestState()
assert(#serverEvents == 2 and shown().loaded == false)

io.write("menuScoreboard: all passed\n")
