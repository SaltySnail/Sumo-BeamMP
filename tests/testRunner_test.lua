-- Tests for the admin menu's test runner (Server/Sumo/SumoTestRunner.lua), its tests (SumoTests.lua)
-- and how Sumo.lua uses them. Run from the repository root with any Lua 5.3 interpreter:
--   lua tests/testRunner_test.lua
dofile("Server/Sumo/SumoTestRunner.lua")
dofile("Server/Sumo/SumoTests.lua")
local R = SumoTestRunner
local shippedTests = SumoTests

local function equal(actual, expected, what)
	if actual ~= expected then
		error(what .. ": expected " .. tostring(expected) .. ", got " .. tostring(actual), 2)
	end
end

local COVET, MIRAMAR, NINE = "vehicles/covet/Covet.pc", "vehicles/miramar/Miramar.pc", "vehicles/nine/Nine.pc"
local sent, finished
local function newEnv(files)
	sent, finished = {}, nil
	return {
		arenas = {
			Star = {spawnLocations = {{x = 1}, {x = 2}}, goals = {{}}},
			Grid = {spawnLocations = {{x = 3}}, goals = {{}}},
		},
		classes = {Mini = {COVET, MIRAMAR}, Old = {NINE}},
		readCar = function(path)
			local car = (files or {[COVET] = {model = "covet"}, [MIRAMAR] = {model = "miramar"}, [NINE] = {model = "nine"}})[path]
			if car then return car end
			return nil, "file not found"
		end,
		showArena = function(name) table.insert(sent, {show = name}) end,
		request = function(id, action, args) table.insert(sent, {id = id, action = action, args = args}) end,
		cleanup = function() table.insert(sent, {cleanup = true}) end,
		onChange = function() end,
		onFinish = function(report) finished = report end,
	}
end

local function lastRequest() -- the last question for the game, nil when it was answered already
	local message = sent[#sent]
	return message and message.id and not message.answered and message or nil
end

-- ticks until the run is over, answer(action, args) plays the game
local function finish(answer)
	for _ = 1, 2000 do
		if not R.isRunning() then return finished end
		local request = lastRequest()
		if request then
			request.answered = true
			R.reply(request.id, answer(request.action, request.args))
		else
			R.tick()
		end
	end
	error("the run never finished")
end

local function allFine() return {problems = {}} end

-- every selected car is tested on every selected arena
do
	SumoTests = shippedTests
	assert(R.start({"carsOnSpawns"}, {wait = 5}, newEnv()))
	local tested = {}
	local report = finish(function(action, args)
		if action == "carsOnSpawns" then
			table.insert(tested, args.config.model .. #args.spawns)
			equal(args.seconds, 5, "wait time")
		end
		return allFine()
	end)
	equal(table.concat(tested, " "), "covet1 miramar1 nine1 covet2 miramar2 nine2", "all cars on all arenas")
	equal(report.passed, 6, "passed")
	equal(report.failed, 0, "failed")
	equal(sent[#sent].cleanup, true, "cleans up at the end")
end

-- arena and class selection
do
	assert(R.start({"carsOnSpawns"}, {arena = "Star", class = "Old", wait = 5}, newEnv()))
	local report = finish(allFine)
	equal(#report.results, 1, "one car on one arena")
	equal(report.results[1].name, "Star, nine/Nine", "result name")
end

-- a bad spawn is a failure and the run goes on
do
	assert(R.start({"carsOnSpawns"}, {arena = "Star", class = "Mini", wait = 5}, newEnv()))
	local report = finish(function(action, args)
		if action == "carsOnSpawns" and args.config.model == "covet" then
			return {problems = {{spawn = 2, problem = "fell off"}}}
		end
		return allFine()
	end)
	equal(report.failed, 1, "failed")
	equal(report.passed, 1, "the next car is still tested")
	equal(report.failures[1].name, "Star, spawn 2, covet/Covet", "names the spawn")
	equal(report.failures[1].problem, "fell off", "says what is wrong")
end

-- a missing car file never stops the run (it used to hang the old test)
do
	assert(R.start({"carFiles", "carsOnSpawns"}, {arena = "Star", class = "Mini", wait = 5}, newEnv({[MIRAMAR] = {model = "miramar"}})))
	local report = finish(allFine)
	equal(report.failed, 2, "reported by both tests")
	equal(report.failures[1].name, "Mini, covet/Covet", "file test name")
	equal(report.failures[1].problem, "file not found", "file test problem")
	equal(report.passed, 2, "the other car passes both")
end

-- a car file for another model
do
	assert(R.start({"carFiles"}, {class = "Old"}, newEnv({[NINE] = {model = "covet"}})))
	local report = finish(allFine)
	equal(report.failures[1].problem, "is a covet, but is in the nine folder", "wrong model")
end

-- the game doesn't answer, or answers with an error
do
	assert(R.start({"carsOnSpawns"}, {arena = "Star", class = "Old", wait = 5}, newEnv()))
	for _ = 1, 500 do
		R.tick() -- never answers
	end
	equal(R.isRunning(), false, "gives up waiting")
	equal(finished.failures[1].problem, "the game didn't answer", "timeout")

	assert(R.start({"carsOnSpawns"}, {arena = "Star", class = "Old", wait = 5}, newEnv()))
	local report = finish(function(action)
		if action == "carsOnSpawns" then return nil, "boom" end
		return {}
	end)
	equal(report.failures[1].problem, "boom", "error from the game")
end

-- broken tests and tests that check nothing are failures, later tests still run
do
	SumoTests = {
		{id = "broken", name = "Broken", run = function() error("oops") end},
		{id = "nothing", name = "Nothing", run = function() end},
		{id = "good", name = "Good", run = function(t) t.wait(3) t.check("fine") end},
	}
	assert(R.start(nil, {}, newEnv())) -- nil runs every test
	local report = finish(allFine)
	equal(report.failed, 2, "failed")
	assert(report.failures[1].problem:find("oops"), "says how the test broke")
	equal(report.failures[2].problem, "didn't check anything", "empty test")
	equal(report.passed, 1, "passed")
	equal(#R.list(), 3, "a test in the list shows up in the menu by itself")
	equal(R.list()[1].name, "Broken", "in the order of the file")
end

-- stopping, late answers and invalid starts
do
	SumoTests = shippedTests
	local ok, problem = R.start({"nope"}, {}, newEnv())
	equal(ok, false, "unknown test")
	assert(problem:find("nope"), "names the unknown test")
	equal(R.start({"carFiles"}, {arena = "Gone"}, newEnv()), false, "unknown arena")
	equal(R.start({"carFiles"}, {class = "Gone"}, newEnv()), false, "unknown class")

	assert(R.start({"carsOnSpawns"}, {wait = 5}, newEnv()))
	equal(R.start({"carFiles"}, {}, newEnv()), false, "one run at a time")
	R.tick()
	local old = lastRequest()
	R.stop("stopped")
	equal(R.isRunning(), false, "stopped")
	equal(finished.stopped, "stopped", "the report says it was stopped")
	equal(sent[#sent].cleanup, true, "stopping cleans up")
	R.reply(old.id, {problems = {}}) -- must not do anything
	R.tick()

	assert(R.start({"carsOnSpawns"}, {wait = 5}, newEnv()))
	R.tick()
	R.reply(old.id, nil, "late answer of the previous run")
	equal(R.report().failed, 0, "answers of an earlier run are ignored")
	R.stop("stopped")
end

-- ---- Sumo.lua: who can run tests, and tests and rounds never run together ------------------------------
local players, events, chat, json, written = {[0] = "Admin", [1] = "Guest"}, {}, {}, {}, {}
Util = {
	JsonEncode = function(data) return data end,
	JsonPrettify = function(data) return data end,
	JsonMinify = function(data) return data end,
	JsonDecode = function(text) return type(text) == "table" and text or json[text] end,
}
MP = {
	GetPlayers = function() return players end,
	GetPlayerCount = function() return 2 end,
	GetPlayerName = function(id) return players[id] end,
	IsPlayerConnected = function(id) return players[id] ~= nil end,
	GetPlayerVehicles = function() return {} end,
	SendChatMessage = function(_, text) table.insert(chat, text) end,
	TriggerClientEvent = function(id, name, data) table.insert(events, {id = id, name = name, data = data}) end,
}
MP.TriggerClientEventJson = MP.TriggerClientEvent
json = {
	settings = {chatCommands = true, admins = {"Admin"}, autoStart = true},
	configs = {Mini = {COVET}},
	arenas = {Star = {spawnLocations = {{x = 1}}, goals = {{}, {}}}},
	covet = {model = "covet"},
}
local files = {["settings.json"] = "settings", ["allowedConfigs.json"] = "configs", ["arenas.json"] = "arenas", [COVET] = "covet"}
io.open = function(path, mode)
	path = path:gsub("^Resources/Server/Sumo/Data/", "")
	if mode == "w" then return {write = function(_, data) written[path] = data end, close = function() end} end
	if not files[path] then return nil end
	return {read = function() return files[path] end, close = function() end}
end
local realPrint = print
print = function() end
dofile("Server/Sumo/Sumo.lua")
loadSettings()
loadSumoArenas()

local messages = 0
local function encoded(data) -- what a client sends
	messages = messages + 1
	json["message" .. messages] = data
	return "message" .. messages
end

local function sentTo(name, id)
	local found = {}
	for _, event in ipairs(events) do
		if event.name == name and (id == nil or event.id == id) then table.insert(found, event.data) end
	end
	return found
end

do
	sumoTestAction(1, encoded({action = "run", tests = {"carsOnSpawns"}, wait = 5}))
	equal(R.isRunning(), false, "only admins run tests")

	sumoTestAction(0, encoded({action = "run", tests = {"carsOnSpawns"}, arena = "", class = "", wait = 5}))
	equal(R.isRunning(), true, "started from the menu")
	for _ = 1, 3 do sumoTimer() end
	equal(#sentTo("sumoTestRequest", 0) > 0, true, "the admin's game gets the request")
	for _, name in ipairs({"sumoTestRequest", "spawnSumoObstacles", "setSumoCurrentArena", "spawnSumoGoal"}) do
		equal(#sentTo(name, 1) + #sentTo(name, -1), 0, name .. " is not sent to other players")
	end

	sumo({playerID = 0}, "start")
	-- the answer is a pop-up unless the command was typed in chat (claude/sumo-status-bar: replySumo)
	local notes = sentTo("sumoNotify", 0)
	assert((chat[#chat] or ""):find("test") or tostring(type(notes[#notes]) == "table" and notes[#notes].message or notes[#notes] or ""):find("test"), "no round during a test")
	for _ = 1, 40 do sumoTimer() end -- auto start is on with enough players
	equal(#sentTo("setSumoStage"), 0, "auto start waits for the tests")

	local requests = sentTo("sumoTestRequest", 0)
	sumoTestReply(1, encoded({id = requests[#requests].id, error = "not yours"}))
	equal(R.report().failed, 0, "only the admin that runs the tests can answer")

	sumo({playerID = 0}, "stop test")
	equal(R.isRunning(), false, "/sumo stop test")
	equal(written["testResults.json"].stopped ~= nil, true, "results are saved")

	sumo({playerID = 0}, "test 7")
	equal(R.isRunning(), true, "/sumo test <seconds>")
	equal(R.report().wait, 7, "wait time of the command")
	onPlayerDisconnect(0)
	equal(R.isRunning(), false, "stops when the admin leaves")
end

realPrint("all test runner tests passed")
