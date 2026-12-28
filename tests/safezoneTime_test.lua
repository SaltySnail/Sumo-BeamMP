-- Tests for the safezone time per arena in Server/Sumo/Sumo.lua. Run from the repository root with Neovim:
--   nvim -l tests/safezoneTime_test.lua
local function equal(actual, expected, what)
	if actual ~= expected then error(what .. ": expected " .. tostring(expected) .. ", got " .. tostring(actual), 2) end
end
local function near(actual, expected, what)
	if math.abs(actual - expected) > 1e-6 then error(what .. ": expected " .. expected .. ", got " .. tostring(actual), 2) end
end

local function copy(value)
	if type(value) ~= "table" then return value end
	local result = {}
	for k, v in pairs(value) do result[k] = copy(v) end
	return result
end

local events, chat = {}, {}
local function arenaWith(time) return {goals = {{x = 1, y = 0, z = 0}, {x = 2, y = 0, z = 0}, {x = 3, y = 0, z = 0}}, spawnLocations = {{x = 1}, {x = 2}}, safezoneTime = time} end
-- "JSON": every encoded table is remembered under a number, the text is that number
local encoded = {}
local function encode(data) table.insert(encoded, copy(data)) return "json" .. #encoded end
local function decode(text) return copy(encoded[tonumber(text:match("^json(%d+)$"))]) end
local files = {
	["settings.json"] = {chatCommands = true, admins = {"Admin"}, randomVehicles = false},
	["allowedConfigs.json"] = {Mini = {"a.pc"}},
	["arenas.json"] = {Plain = arenaWith(nil), Fast = arenaWith(10), Slow = arenaWith(45), Broken = arenaWith("abc"), Tiny = arenaWith(1)},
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
	SendChatMessage = function(_, text) table.insert(chat, text) end,
	TriggerClientEvent = function(id, name, data)
		table.insert(events, {id = id, name = name, data = copy(data)})
		if name == "requestSumoGoalCount" then setSumoGoalCount(0, 3) end
	end,
}
MP.TriggerClientEventJson = MP.TriggerClientEvent
io.open = function(path, mode)
	path = path:gsub("^Resources/Server/Sumo/Data/", "")
	if mode == "w" then return {write = function(_, data) files[path] = data end, close = function() end} end
	if not files[path] then return nil end
	return {read = function() return files[path] end, close = function() end}
end
os.remove = function(path) -- the lock files around the scores
	path = path:gsub("^Resources/Server/Sumo/Data/", "")
	files[path] = nil
	return true
end
local realPrint, log = print, {}
print = function(...) table.insert(log, table.concat(vim.tbl_map(tostring, {...}), "\t")) end
for _, file in ipairs(vim.fn.glob("Server/Sumo/*.lua", true, true)) do -- BeamMP loads every file of the plugin
	if vim.fn.fnamemodify(file, ":t") ~= "Sumo.lua" then dofile(file) end
end
dofile("Server/Sumo/Sumo.lua")
loadSettings()
loadSumoArenas()

local function gameTime() -- as last sent to everyone
	for i = #events, 1, -1 do
		if events[i].name == "updateSumoGameState" and events[i].data.time then return events[i].data.time end
	end
	return -100
end

local function endRound()
	sumoGameEnd("manual")
	for _ = 1, 20 do sumoTimer() end
end

-- plays a round like a client sees it: the goals with the game time and the scale they spawn with
local function play(arenaName, seconds)
	events, chat = {}, {}
	sumo({playerID = 0}, "arena " .. arenaName)
	sumo({playerID = 0}, "start 5")
	local state, goals, read = {}, {}, 0
	local function readEvents()
		while read < #events do
			read = read + 1
			local event = events[read]
			if event.name == "updateSumoGameState" or event.name == "receiveSumoGameState" then
				for k, v in pairs(event.data) do state[k] = v end
			elseif event.name == "spawnSumoGoal" then
				table.insert(goals, {time = state.time, scale = state.goalScale or 1}) -- like the client does
			end
		end
	end
	readEvents()
	local setup = copy(state)
	for _ = 1, seconds + 60 do
		if state.time > seconds then break end
		sumoGameRunningLoop()
		readEvents()
	end
	assert(state.time > seconds, arenaName .. ": the round stopped at " .. tostring(state.time))
	local last = copy(state)
	endRound()
	return goals, setup, last
end

do -- an arena without a time plays like it always did
	local goals, setup = play("Plain", 95)
	equal(setup.safezoneLength, 30, "default length")
	equal(#goals, 4, "goals in 95 s")
	for i, goal in ipairs(goals) do
		if i > 1 then equal(goal.time, (i - 1) * 30, "goal " .. i .. " spawns") end
		near(goal.scale, 0.7 ^ (i - 1), "goal " .. i .. " scale")
	end
end

do -- every arena has its own time, and the clients know when each safezone closes
	local goals, setup, last = play("Slow", 100)
	equal(setup.safezoneLength, 45, "slow length")
	equal(setup.safezoneEndTime, 45, "the first safezone closes at 45")
	equal(goals[2].time, 45, "second goal")
	equal(goals[3].time, 90, "third goal")
	equal(last.safezoneEndTime, 135, "the third safezone closes at 135")
	near(goals[3].scale, 0.7 ^ 3, "90 s in is as small as on a 30 s arena")

	goals, setup = play("Fast", 65)
	equal(setup.safezoneLength, 10, "a new round uses the new arena's time")
	equal(goals[7].time, 60, "seventh goal")
	near(goals[7].scale, 0.7 ^ 2, "60 s in is as small as on a 30 s arena")
end

do -- values typed into arenas.json by hand
	local _, setup = play("Broken", 1)
	equal(setup.safezoneLength, 30, "text falls back to the default")
	_, setup = play("Tiny", 1)
	equal(setup.safezoneLength, 10, "too short is raised to the minimum")
end

do -- the command
	sumo({playerID = 1}, "safezone time Plain 20")
	equal(savedArenas().Plain.safezoneTime, nil, "only admins set it")
	sumo({playerID = 0}, "safezone time Plain 20")
	equal(savedArenas().Plain.safezoneTime, 20, "saved")
	equal(#savedArenas().Plain.goals, 3, "goals are kept")
	equal(savedArenas().Slow.safezoneTime, 45, "other arenas are kept")
	sumo({playerID = 0}, "safezone time Plain 999")
	equal(savedArenas().Plain.safezoneTime, 120, "at most 120")
	sumo({playerID = 0}, "safezone time Plain abc")
	equal(savedArenas().Plain.safezoneTime, 120, "not a number changes nothing")
	sumo({playerID = 0}, "safezone time Nowhere 20")
	equal(savedArenas().Nowhere, nil, "unknown arenas are not created")
	local _, setup = play("Plain", 1)
	equal(setup.safezoneLength, 120, "used by the next round")
end

do -- an edit during a round waits for the next one
	sumo({playerID = 0}, "arena Fast")
	sumo({playerID = 0}, "start 5")
	events = {}
	sumo({playerID = 0}, "safezone time Fast 60")
	for _ = 1, 25 do sumoGameRunningLoop() end
	for _, event in ipairs(events) do
		if event.name == "updateSumoGameState" then equal(event.data.safezoneLength, nil, "length during the round") end
	end
	endRound()
end

do -- a player who joins halfway a round gets the countdown, one who joins between rounds doesn't
	events = {}
	onPlayerJoin(1)
	for _, event in ipairs(events) do assert(event.name ~= "watchSumoRound", "no round to watch") end
	sumo({playerID = 0}, "arena Slow")
	sumo({playerID = 0}, "start 5")
	while gameTime() < 50 do sumoGameRunningLoop() end
	events = {}
	onPlayerJoin(1)
	local watched
	for _, event in ipairs(events) do
		if event.name == "watchSumoRound" then
			equal(event.id, 1, "only sent to the joiner")
			watched = event.data
		end
	end
	assert(watched, "the joiner gets the countdown")
	equal(watched.time, 50, "game time")
	equal(watched.safezoneLength, 45, "length")
	equal(watched.safezoneEndTime, 90, "closes at")
	equal(watched.gameRunning, nil, "the joiner is not put in the round")
	assert(next(watched.players), "and who they can spectate")
	for name, player in pairs(watched.players) do
		equal(player.dead, false, name .. " is dead")
		equal(player.chosenConfig, nil, "not their whole car")
	end
	endRound()
end

do -- saving goals and spawns keeps the time
	sumoSaveArena(0, encode({name = "Slow", goals = {{x = 9}}, spawnLocations = {{x = 9}}}))
	equal(savedArenas().Slow.safezoneTime, 45, "time after saving the points")
	equal(#savedArenas().Slow.goals, 1, "goals after saving the points")
end

do -- the weather and time of day of an arena, saved from the admin menu (the client's SumoEnvironment.lua)
	events = {}
	sumoSaveArenaEnvironment(1, encode({arena = "Slow", environment = {theme = "night"}}))
	equal(savedArenas().Slow.environment, nil, "only admins save it")
	sumoSaveArenaEnvironment(0, encode({arena = "Slow", environment = {theme = "spooky", time = 1.5, fog = -1, clouds = "0.25", snow = true, extra = "x"}}))
	local saved = savedArenas().Slow.environment
	equal(saved.theme, "spooky", "theme")
	equal(saved.time, 1, "time at most 1")
	equal(saved.fog, 0, "no negative fog")
	equal(saved.clouds, 0.25, "numbers as text")
	equal(saved.snow, true, "snow")
	sumoSaveArenaEnvironment(0, encode({arena = "Slow", environment = {lights = "on"}}))
	equal(savedArenas().Slow.environment.lights, "on", "lights")
	sumoSaveArenaEnvironment(0, encode({arena = "Slow", environment = {lights = "bright"}}))
	equal(savedArenas().Slow.environment, nil, "unknown lights are dropped")
	sumoSaveArenaEnvironment(0, encode({arena = "Slow", environment = {theme = "spooky", time = 1.5, fog = -1, clouds = "0.25", snow = true, extra = "x"}}))
	saved = savedArenas().Slow.environment
	equal(saved.extra, nil, "unknown fields are dropped")
	equal(#savedArenas().Slow.goals, 1, "goals are kept")
	equal(savedArenas().Slow.safezoneTime, 45, "the safezone time is kept")
	local broadcast = false
	for _, event in ipairs(events) do if event.name == "setSumoArenasData" and event.id == -1 then broadcast = true end end
	assert(broadcast, "everyone gets the new arenas")
	sumoSaveArena(0, encode({name = "Slow", goals = {{x = 8}}, spawnLocations = {{x = 8}}}))
	equal(savedArenas().Slow.environment.theme, "spooky", "saving goals and spawns keeps the weather")
	sumoSaveArenaEnvironment(0, encode({arena = "Slow", environment = {theme = "bad theme!", snow = "yes"}}))
	equal(savedArenas().Slow.environment, nil, "nothing valid left removes it")
	sumoSaveArenaEnvironment(0, encode({arena = "Slow", environment = {fog = 0.01}}))
	sumoSaveArenaEnvironment(0, encode({arena = "Slow", environment = false}))
	equal(savedArenas().Slow.environment, nil, "back to the theme")
	sumoSaveArenaEnvironment(0, encode({arena = "Nowhere", environment = {fog = 0.01}}))
	equal(savedArenas().Nowhere, nil, "unknown arenas are not created")
	sumoSaveArenaEnvironment(0, "not json")
end

do -- when the moving parts of an arena move, saved from the arena editor (the client's SumoMovers.saveMotion)
	files["arenas/Slow/moving.json"] = encode({parts = {{type = "lift", position = {0, 0, 0}, travel = 4, wait = 3, move = 4, phase = 0}}})
	files["arenas/Slow/obstacles.prefab.json"] = "{}"
	local function shown() -- the parts that the clients showing Slow get now
		for i = #events, 1, -1 do
			local data = events[i].name == "updateSumoObstacles" and decode(events[i].data)
			if data and data.arena == "Slow" then return data.movers end
		end
	end
	events = {}
	sumoSaveArenaMotion(1, encode({arena = "Slow", motion = "off"}))
	equal(savedArenas().Slow.motion, nil, "only admins save it")
	sumoSaveArenaMotion(0, encode({arena = "Slow", motion = "round"}))
	equal(savedArenas().Slow.motion, "round", "only during rounds")
	assert(shown() and shown().start == nil, "they stop right away where Slow is shown")
	equal(savedArenas().Slow.environment, nil, "the weather is kept")
	equal(#savedArenas().Slow.goals, 1, "the goals are kept")
	sumoSaveArena(0, encode({name = "Slow", goals = {{x = 7}}, spawnLocations = {{x = 7}}}))
	equal(savedArenas().Slow.motion, "round", "saving goals and spawns keeps it")
	sumoSaveArenaMotion(0, encode({arena = "Slow", motion = "always"}))
	equal(savedArenas().Slow.motion, nil, "always is the default, not written")
	equal(shown().start, SumoMovers.IDLE_START, "moving on the idle clock outside a round")
	sumoSaveArenaMotion(0, encode({arena = "Slow", motion = "spin"}))
	equal(savedArenas().Slow.motion, nil, "unknown is always")
	sumoSaveArenaMotion(0, encode({arena = "Nowhere", motion = "off"}))
	equal(savedArenas().Nowhere, nil, "unknown arenas are not created")
	sumoSaveArenaMotion(0, "not json")
	files["arenas/Slow/moving.json"], files["arenas/Slow/obstacles.prefab.json"] = nil, nil
end

do -- a round takes a few lines in the server log, not one per arena, goal or car
	log = {}
	play("Fast", 95)
	local text = table.concat(log, "\n")
	assert(#log <= 6, "a short log, got " .. #log .. " lines:\n" .. text)
	assert(text:find("[Sumo] Round starting in Fast, 2 player(s): Admin, Guest", 1, true) and text:find("[Sumo] Round over after ", 1, true), text)
	assert(text:find("scores.lock is released", 1, true), "the deploy waits for this line")
	for _, line in ipairs(log) do assert(line:sub(1, 7) == "[Sumo] " and not line:find("[Sumo] [Sumo]", 1, true), line) end
end

realPrint("all safezone time tests passed")
