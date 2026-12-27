-- Tests for who joins a round (Server/Sumo/Sumo.lua). Run from the repository root with any Lua 5.3 interpreter:
--   lua tests/pickToJoin_test.lua
-- With random vehicles and the car selection on, picking a car joins the round. Players that already have a car
-- join without a pick too, with a random car.
-- With any other settings a car or the "Join next round" toggle signs a player up.
local CAR1, CAR2 = "vehicles/a/one.pc", "vehicles/b/two.pc"

local files, players, cars, events, chat -- the fake server
local guests = {} -- player ID -> the IP address of a guest
local realOpen, realPrint = io.open, print

-- "JSON" is a key into this table, so the tests don't need a JSON library
local json = {}
Util = {
	JsonEncode = function(data) return data end,
	JsonPrettify = function(data) return data end,
	JsonMinify = function(data) return data end,
	JsonDecode = function(text) return json[text] end,
}
MP = {
	GetPlayers = function() return players end,
	GetPlayerCount = function() local n = 0 for _ in pairs(players) do n = n + 1 end return n end,
	GetPlayerName = function(id) return players[id] end,
	IsPlayerConnected = function(id) return players[id] ~= nil end,
	GetPlayerVehicles = function(id) return cars[id] end,
	IsPlayerGuest = function(id) return guests[id] ~= nil end,
	GetPlayerIdentifiers = function(id) return {ip = guests[id] or "127.0.0.1"} end,
	SendChatMessage = function(_, text) table.insert(chat, text) end,
	TriggerClientEvent = function(id, name, data) table.insert(events, {id = id, name = name, data = data}) end,
}
MP.TriggerClientEventJson = MP.TriggerClientEvent

local function sent(name, id) -- the data of every event with this name (to this player)
	local found = {}
	for _, event in ipairs(events) do
		if event.name == name and (id == nil or event.id == id) then table.insert(found, event.data) end
	end
	return found
end

local function last(name) local all = sent(name) return all[#all] end
local function stageName() return (last("setSumoStage") or {name = "idle"}).name end
local function tick(times) for _ = 1, times do sumoTimer() end end
local function inRound() -- sorted names of the players in the round
	local names = {}
	for name in pairs(last("receiveSumoGameState").players or {}) do table.insert(names, name) end
	table.sort(names)
	return table.concat(names, ",")
end

local function equal(actual, expected, what)
	if actual ~= expected then
		error(what .. ": expected " .. tostring(expected) .. ", got " .. tostring(actual), 2)
	end
end

local function start(settings, connected, withCar) -- a fresh server
	settings.chatCommands = true
	settings.vehicleSelectionTime = 20
	json = {settings = settings, configs = settings.noCars and {} or {Mini = {CAR1, CAR2}}, car = {model = "a"}}
	local goal = {x = 0, y = 0, z = 0}
	json.arenas = {Alpha = {goals = {goal, goal, goal}}, Beta = {goals = {goal, goal, goal}}}
	files = {["settings.json"] = "settings", ["allowedConfigs.json"] = "configs", ["arenas.json"] = "arenas", [CAR1] = "car", [CAR2] = "car"}
	players, cars, events, chat, guests = {}, {}, {}, {}, {}
	for id, name in ipairs(connected) do players[id] = name end
	for _, id in ipairs(withCar or {}) do cars[id] = {} end
	io.open = function(path)
		local contents = files[(path:gsub("^Resources/Server/Sumo/Data/", ""))]
		if not contents then return nil end
		return {read = function() return contents end, close = function() end, write = function() end}
	end
	print = function() end
	for _, file in ipairs(vim.fn.glob("Server/Sumo/*.lua", true, true)) do -- BeamMP loads every file of the plugin
		if vim.fn.fnamemodify(file, ":t") ~= "Sumo.lua" then dofile(file) end
	end
	dofile("Server/Sumo/Sumo.lua")
	loadSettings()
	loadSumoArenas() -- the server reads the arenas from arenas.json (claude/server-referee)
end

local tests = {}
local function test(name, run) table.insert(tests, {name = name, run = run}) end
local PICK = function(extra)
	local settings = {randomVehicles = true, vehicleSelection = true, playersNeededForGame = 2}
	for key, value in pairs(extra or {}) do settings[key] = value end
	return settings
end

test("auto start opens the selection for players without a car, pickers are in", function()
	start(PICK({autoStart = true}), {"ann", "bob", "cas"})
	tick(30)
	equal(stageName(), "vehicleSelect", "stage")
	sumoChooseVehicle(1, "1")
	sumoChooseVehicle(2, "2")
	tick(20)
	equal(stageName(), "round", "stage")
	equal(inRound(), "ann,bob", "players")
	local ann = last("receiveSumoGameState").players.ann
	equal(ann.ID, 1, "ID")
	equal(ann.dead, false, "dead")
	equal(ann.chosenConfigPath, CAR1, "car")
end)

test("having a car joins with a random car, the toggle does not join", function()
	start(PICK(), {"ann", "bob", "cas", "dan"}, {3})
	setSumoJoinNextRound(4, "true")
	sumo({playerID = 1}, "start")
	equal(table.concat(last("setSumoStage").withCar, ","), "cas", "in without a pick")
	sumoChooseVehicle(1, "1")
	tick(20)
	equal(inRound(), "ann,cas", "players")
	local cas = last("receiveSumoGameState").players.cas
	assert(cas.chosenConfigPath == CAR1 or cas.chosenConfigPath == CAR2, "cas got no random car")
	equal(cas.ID, 3, "ID")
end)

test("nobody picks but enough players have a car: everyone gets a random car", function()
	start(PICK({autoStart = true}), {"ann", "bob", "cas"}, {1, 2})
	tick(50)
	equal(stageName(), "round", "stage")
	equal(inRound(), "ann,bob", "players")
end)

test("a pick wins over the random car", function()
	start(PICK(), {"ann", "bob"}, {1, 2})
	sumo({playerID = 1}, "start")
	sumoChooseVehicle(1, "2")
	tick(20)
	equal(inRound(), "ann,bob", "players")
	equal(last("receiveSumoGameState").players.ann.chosenConfigPath, CAR2, "car")
end)

test("a car spawned or removed during the selection counts at the end", function()
	start(PICK(), {"ann", "bob", "cas"}, {1, 2})
	sumo({playerID = 1}, "start")
	tick(5)
	cars[2], cars[3] = nil, {}
	tick(1)
	equal(table.concat(last("updateSumoStage").withCar, ","), "ann,cas", "in without a pick")
	tick(20)
	equal(inRound(), "ann,cas", "players")
end)

test("everyone picked shortens the wait, one missing pick does not", function()
	start(PICK(), {"ann", "bob", "cas"})
	sumo({playerID = 1}, "start")
	sumoChooseVehicle(1, "1")
	sumoChooseVehicle(2, "1")
	tick(3)
	equal(stageName(), "vehicleSelect", "stage with a missing pick")
	sumoChooseVehicle(3, "1")
	tick(3)
	equal(stageName(), "round", "stage")
end)

test("someone who joins during the selection can pick", function()
	start(PICK(), {"ann", "bob"})
	sumo({playerID = 1}, "start")
	tick(5)
	players[3] = "cas"
	sumoChooseVehicle(1, "1")
	sumoChooseVehicle(3, "2")
	tick(20)
	equal(inRound(), "ann,cas", "players")
end)

test("too few picks cancels, auto start counts down again", function()
	start(PICK({autoStart = true}), {"ann", "bob"})
	tick(30)
	sumoChooseVehicle(1, "1")
	tick(20)
	equal(stageName(), "idle", "stage")
	equal(#sent("receiveSumoGameState"), 0, "rounds started")
	tick(29)
	equal(stageName(), "idle", "stage during the countdown")
	tick(1)
	equal(stageName(), "vehicleSelect", "stage after the countdown")
	equal(next(last("setSumoStage").picks), nil, "old picks")
end)

test("too few picks without auto start stays idle", function()
	start(PICK(), {"ann", "bob"})
	sumo({playerID = 1}, "start")
	tick(80)
	equal(stageName(), "idle", "stage")
	equal(#sent("receiveSumoGameState"), 0, "rounds started")
end)

test("a pick is gone when the player leaves", function()
	start(PICK(), {"ann", "bob", "cas"})
	sumo({playerID = 1}, "start")
	sumoChooseVehicle(1, "1")
	sumoChooseVehicle(2, "1")
	onPlayerDisconnect(2)
	players[2] = nil
	tick(5)
	players[4] = "bob" -- rejoined without picking again
	tick(20)
	equal(stageName(), "idle", "stage")
end)

test("only players in the round are teleported and blown up", function()
	start(PICK(), {"ann", "bob", "cas"})
	sumo({playerID = 1}, "start")
	sumoChooseVehicle(1, "1")
	sumoChooseVehicle(2, "1")
	tick(20)
	cars[3] = {} -- spawned a car after the round was set up
	markSumoVehicleToExplode(1, "ann")
	markSumoVehicleToExplode(3, "cas")
	for _ = 1, 45 + 35 do
		for id = 1, 2 do if not cars[id] then cars[id] = {} onVehicleSpawn(id, 0, "") end end
		tick(1)
	end
	assert(#sent("teleportToSumoArena", 1) > 0, "ann was not teleported")
	equal(#sent("teleportToSumoArena", 3), 0, "teleports of cas")
	local exploded = {}
	for _, name in ipairs(sent("explodeSumoCar")) do exploded[name] = true end
	equal(exploded.ann, true, "ann exploded")
	equal(exploded.cas, nil, "cas exploded")
end)

test("the round stops when pickers leave during the countdown", function()
	start(PICK(), {"ann", "bob", "cas"})
	sumo({playerID = 1}, "start")
	sumoChooseVehicle(1, "1")
	sumoChooseVehicle(2, "1")
	tick(20)
	cars[3] = {} -- spawned a car after the round was set up
	onVehicleSpawn(1, 0, "")
	onPlayerDisconnect(2)
	players[2] = nil
	tick(50)
	equal(stageName(), "idle", "stage")
end)

local function startPicked(names, settings) -- a round in which everyone picked a car, up to the moment the cars have to spawn
	start(PICK(settings), names)
	sumo({playerID = 1}, "start")
	for id = 1, #names do sumoChooseVehicle(id, "1") end
	while stageName() ~= "round" do tick(1) end
end
local function clock() -- the round time the clients have
	local time
	for _, state in ipairs(sent("updateSumoGameState")) do time = state.time or time end
	return time
end
local function spawnCar(id) cars[id] = {[0] = "car"} return onVehicleSpawn(id, 0, '{"jbm":"a"}') end

test("the round waits for the car of everyone", function()
	startPicked({"ann", "bob", "cas"})
	tick(5)
	local updates = #sent("updateSumoGameState")
	equal(clock(), -42, "the clients spawn their car at this time")
	spawnCar(1)
	spawnCar(2)
	tick(35)
	equal(#sent("updateSumoGameState"), updates, "an update now would make every client spawn again")
	equal(table.concat(last("setSumoStatus").names, ","), "cas", "waiting for")
	equal(spawnCar(3), nil, "a slow car is allowed")
	tick(1)
	equal(clock(), -41, "clock")
	tick(41)
	equal(clock(), 0, "the round starts")
end)

test("a player whose car never comes is out of the round", function()
	startPicked({"ann", "bob", "cas"})
	spawnCar(1)
	spawnCar(2)
	tick(60)
	equal(clock(), -42, "still waiting")
	tick(1)
	equal(clock(), -41, "the others go on")
	equal(last("updateSumoGameState").players.cas, "remove", "the clients know")
	equal(spawnCar(3), 1, "their car is too late")
	tick(45)
	equal(#sent("teleportToSumoArena", 3), 0, "teleports of cas")
	assert(#sent("teleportToSumoArena", 1) > 0, "ann plays")
end)

test("the round stops when too few cars came", function()
	for _, selection in ipairs({true, false}) do
		if selection then
			startPicked({"ann", "bob"})
		else
			start(PICK({vehicleSelection = false}), {"ann", "bob"})
			setSumoJoinNextRound(1, "true")
			setSumoJoinNextRound(2, "true")
			sumo({playerID = 1}, "start")
		end
		equal(stageName(), "round", "stage")
		spawnCar(1)
		tick(61 + 40)
		equal(stageName(), "idle", "stage with selection " .. tostring(selection))
	end
end)

test("nobody waits for a player that left", function()
	startPicked({"ann", "bob", "cas"})
	spawnCar(1)
	spawnCar(2)
	tick(10)
	onPlayerDisconnect(3)
	players[3] = nil
	tick(1)
	equal(clock(), -41, "clock")
end)

test("stopping while waiting ends the round", function()
	startPicked({"ann", "bob"})
	spawnCar(1)
	tick(10)
	sumo({playerID = 1}, "stop")
	tick(12)
	equal(stageName(), "idle", "stage")
end)

test("walking around doesn't count as a car", function()
	startPicked({"ann", "bob"})
	spawnCar(1)
	onVehicleSpawn(2, 0, '{"jbm":"unicycle"}')
	tick(10)
	equal(clock(), -42, "clock")
end)

test("the wait starts over in the next round", function()
	startPicked({"ann", "bob", "cas"})
	spawnCar(1)
	spawnCar(2)
	tick(50)
	sumo({playerID = 1}, "stop")
	tick(12)
	cars = {}
	sumo({playerID = 1}, "start")
	for id = 1, 3 do sumoChooseVehicle(id, "1") end
	tick(20)
	spawnCar(1)
	spawnCar(2)
	tick(30)
	equal(clock(), -42, "still waiting")
	equal(spawnCar(3), nil, "cas is in again")
end)

test("random vehicles off during the selection cancels it", function()
	start(PICK(), {"ann", "bob"})
	sumo({playerID = 1}, "start")
	sumo({playerID = 1}, "random vehicles false")
	tick(1)
	equal(stageName(), "idle", "stage")
end)

test("random vehicles without selection: a car or the toggle joins", function()
	start(PICK({vehicleSelection = false}), {"ann", "bob", "cas"}, {1})
	sumo({playerID = 1}, "start")
	equal(stageName(), "idle", "one signed up is not enough")
	setSumoJoinNextRound(2, "true")
	sumo({playerID = 1}, "start")
	equal(stageName(), "round", "stage")
	equal(inRound(), "ann,bob", "players")
end)

test("own cars: only players with a car join", function()
	start(PICK({randomVehicles = false, autoStart = true}), {"ann", "bob", "cas"}, {1})
	tick(40)
	equal(stageName(), "idle", "one car is not enough")
	cars[2] = {}
	tick(30)
	equal(stageName(), "round", "stage")
	equal(inRound(), "ann,bob", "players")
end)

test("no cars to pick from: the car or toggle rule counts", function()
	start(PICK({noCars = true}), {"ann", "bob"})
	sumo({playerID = 1}, "start")
	equal(stageName(), "idle", "stage")
	equal(last("setSumoPickToJoin"), nil, "nothing sent yet")
	tick(1)
	equal(last("setSumoPickToJoin"), "false", "mode")
end)

test("clients hear when picking a car becomes the way to join", function()
	start(PICK(), {"ann", "bob"})
	tick(1)
	equal(last("setSumoPickToJoin"), "true", "mode")
	tick(5)
	equal(#sent("setSumoPickToJoin"), 1, "only sent on a change")
	sumo({playerID = 1}, "vehicle select false")
	tick(1)
	equal(last("setSumoPickToJoin"), "false", "mode")
	requestSumoStage(2)
	equal(#sent("setSumoPickToJoin", 2), 1, "sent to a new player")
end)

local failed = 0
test("the countdown skips ahead once every game has loaded the cars", function()
	startPicked({"ann", "bob", "cas"})
	tick(3)
	for id = 1, 3 do spawnCar(id) end
	tick(2)
	sumoRoundReady(1, "nil")
	sumoRoundReady(2, "nil")
	tick(1)
	equal(clock(), -39, "one game is still loading")
	sumoRoundReady(3, "nil")
	tick(1)
	equal(clock(), -5, "clock")
	for id = 1, 3 do equal(#sent("teleportToSumoArena", id), 1, "teleports of " .. id) end
	tick(5)
	equal(clock(), 0, "the round starts")
	equal(spawnCar(1), 1, "no new cars after that")
end)

test("a game that never reports only costs the old countdown", function()
	startPicked({"ann", "bob"})
	tick(3)
	spawnCar(1)
	spawnCar(2)
	sumoRoundReady(1, "nil")
	tick(42)
	equal(clock(), 0, "the round starts")
end)

test("players who are ready wait 3 seconds for a silent bot, not for a silent player", function()
	for _, ip in ipairs({"127.0.0.1", "80.1.2.3"}) do
		startPicked({"ann", "bob", "guest1"})
		guests[3] = ip
		tick(3)
		for id = 1, 3 do spawnCar(id) end
		tick(2)
		sumoRoundReady(1, "nil")
		tick(5)
		equal(clock(), -35, "bob is still loading")
		sumoRoundReady(2, "nil")
		tick(3)
		equal(clock(), -32, "time for the bot")
		tick(1)
		equal(clock(), ip == "127.0.0.1" and -5 or -31, "clock with a guest from " .. ip)
	end
end)

test("a round of only bots waits for their reports", function()
	startPicked({"guest1", "guest2"})
	guests = {"127.0.0.1", "127.0.0.1"}
	tick(3)
	spawnCar(1)
	spawnCar(2)
	tick(10)
	equal(clock(), -32, "clock")
	sumoRoundReady(1, "nil")
	sumoRoundReady(2, "nil")
	tick(1)
	equal(clock(), -5, "clock")
end)

test("a report before the cars are there, or from someone outside the round, does not count", function()
	start(PICK(), {"ann", "bob", "cas"})
	sumo({playerID = 1}, "start")
	sumoChooseVehicle(1, "1")
	sumoChooseVehicle(2, "1")
	while stageName() ~= "round" do tick(1) end
	tick(3)
	spawnCar(1)
	for id = 1, 3 do sumoRoundReady(id, "nil") end
	sumoRoundReady(nil, "nil")
	spawnCar(2)
	tick(1)
	equal(clock(), -41, "clock")
	sumoRoundReady(3, "nil")
	tick(1)
	equal(clock(), -40, "clock")
end)

test("nobody waits for the report of a player that left, and the reports are gone in the next round", function()
	startPicked({"ann", "bob", "cas"})
	tick(3)
	for id = 1, 3 do spawnCar(id) end
	sumoRoundReady(1, "nil")
	sumoRoundReady(2, "nil")
	tick(1)
	equal(clock(), -41, "clock")
	onPlayerDisconnect(3)
	players[3], cars[3] = nil, nil
	tick(1)
	equal(clock(), -5, "clock without cas")
	sumo({playerID = 1}, "stop")
	tick(12)
	sumo({playerID = 1}, "start")
	sumoChooseVehicle(1, "1")
	sumoChooseVehicle(2, "1")
	while stageName() ~= "round" do tick(1) end
	tick(3)
	spawnCar(1)
	spawnCar(2)
	tick(1)
	equal(clock(), -41, "clock in the next round")
end)

test("the car selection does not wait for a bot, but does for other guests", function()
	for _, ip in ipairs({"127.0.0.1", "80.1.2.3"}) do
		start(PICK(), {"ann", "bob", "guest1"}, {3})
		guests[3] = ip
		sumo({playerID = 1}, "start")
		sumoChooseVehicle(1, "1")
		tick(4)
		equal(stageName(), "vehicleSelect", "bob has not picked")
		sumoChooseVehicle(2, "1")
		tick(3)
		equal(stageName(), ip == "127.0.0.1" and "round" or "vehicleSelect", "stage with a guest from " .. ip)
	end
end)

test("the car selection does not wait for who sat out the last round, unless the round needs them", function()
	start(PICK(), {"ann", "bob", "cas"})
	local function begin() sumo({playerID = 1}, "start") sumoChooseVehicle(1, "1") end
	begin()
	sumoChooseVehicle(2, "1")
	while stageName() ~= "round" do tick(1) end
	sumo({playerID = 1}, "stop")
	tick(12)
	begin()
	tick(4)
	equal(stageName(), "vehicleSelect", "ann alone is not enough")
	sumoChooseVehicle(2, "1")
	tick(3)
	equal(stageName(), "round", "stage without a pick of cas")
end)

test("the arena vote takes 15 seconds, or 3 after everyone but the bots voted", function()
	local voting = PICK({autoStart = true, arenaVoting = true, arenaVoteOptions = 2})
	local function begin()
		start(voting, {"ann", "bob", "guest1"}, {3})
		json.arenas.Gamma = json.arenas.Beta
		loadSumoArenas()
		guests[3] = "127.0.0.1"
		tick(1)
		equal(stageName(), "arenaVote", "stage")
	end
	begin()
	tick(13)
	equal(stageName(), "arenaVote", "after 14 seconds")
	tick(1)
	equal(stageName(), "vehicleSelect", "after 15 seconds")
	begin()
	sumoVoteArena(1, "1")
	tick(4)
	equal(stageName(), "arenaVote", "bob has not voted")
	sumoVoteArena(2, "1")
	equal(last("updateSumoStage").timeLeft, 3, "time left")
	tick(2)
	equal(stageName(), "arenaVote", "time to change your mind")
	tick(1)
	equal(stageName(), "vehicleSelect", "stage")
end)

for _, t in ipairs(tests) do
	local ok, err = xpcall(t.run, debug.traceback)
	print, io.open = realPrint, realOpen
	print((ok and "ok    " or "FAIL  ") .. t.name .. (ok and "" or "\n" .. err))
	if not ok then failed = failed + 1 end
end
print(#tests - failed .. "/" .. #tests .. " passed")
os.exit(failed == 0)
