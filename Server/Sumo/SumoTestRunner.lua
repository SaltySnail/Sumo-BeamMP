-- Runs the tests of SumoTests.lua, started in the admin menu's Tests tab or with "/sumo test".
-- No BeamMP APIs in here: Sumo.lua passes everything a run needs in env, so it can be tested standalone,
-- see tests/testRunner_test.lua.
--
-- Every test runs in a coroutine, so it can wait for time to pass or for the game to answer.
-- Calls into env are yielded too, so BeamMP functions are always called from the main Lua thread.
--
-- env: arenas (arenas.json), classes (allowedConfigs.json), readCar(path) -> config or nil, problem,
--      showArena(name), request(id, action, args), cleanup(), onChange(), onFinish(report)

SumoTestRunner = {}

local DEFAULT_WAIT, MIN_WAIT, MAX_WAIT = 20, 1, 600 -- seconds a car stands on its spawn
local MAX_RECENT, MAX_FAILURES_SHOWN = 20, 200 -- in the menu, the saved report has everything

local run = nil -- the current run, or the last one when it is over
local lastRequestId = 0

local function sortedKeys(set)
	local list = {}
	for name in pairs(set or {}) do table.insert(list, name) end
	table.sort(list)
	return list
end

local function findTest(id)
	for _, test in ipairs(SumoTests or {}) do
		if test.id == id then return test end
	end
	return nil
end

function SumoTestRunner.list() -- what the menu shows
	local list = {}
	for _, test in ipairs(SumoTests or {}) do
		table.insert(list, {id = test.id, name = test.name, description = test.description or "", perCarAndArena = test.perCarAndArena == true})
	end
	return list
end

function SumoTestRunner.isRunning()
	return run ~= nil and not run.over
end

function SumoTestRunner.report() return run and run.report end

local function addResult(name, problem)
	local report = run.report
	local result = {test = run.test.name, name = name, ok = problem == nil, problem = problem}
	table.insert(report.results, result)
	if problem == nil then
		report.passed = report.passed + 1
	else
		report.failed = report.failed + 1
		table.insert(report.failures, result)
	end
	run.checks = run.checks + 1
end

-- What a test gets as t --------------------------------------------------------------------------------
local function newContext(options, env)
	local t = {}

	local function onMain(callback, ...) return coroutine.yield({call = callback, args = table.pack(...)}) end

	t.arenas = options.arena and {options.arena} or sortedKeys(env.arenas) -- names of the selected arenas
	t.classes = options.class and {options.class} or sortedKeys(env.classes) -- names of the selected classes
	t.waitTime = options.wait -- the seconds filled in in the menu

	-- a result: passed without a problem, failed with one
	function t.check(name, problem) addResult(name, problem) end

	-- what the test is doing now
	function t.status(text) run.report.status = text end

	function t.wait(seconds) coroutine.yield({wait = seconds}) end

	function t.arena(name) return env.arenas[name] or {} end -- the arena's data: spawnLocations and goals

	function t.cars(class) return env.classes[class] or {} end -- paths of the class' .pc files

	function t.carName(path) return (path:gsub("^vehicles/", ""):gsub("%.pc$", "")) end

	function t.readCar(path) return onMain(env.readCar, path) end -- the contents of the .pc file, or nil and the problem

	-- runs an action of Client/lua/ge/extensions/SumoTests.lua in the admin's game
	-- returns its result, or nil and the problem
	function t.ask(action, args, timeout)
		lastRequestId = lastRequestId + 1
		local id = lastRequestId
		onMain(env.request, id, action, args or {})
		return coroutine.yield({reply = id, timeout = timeout or 30})
	end

	-- shows an arena to the admin and moves their camera to it
	function t.showArena(name)
		onMain(env.showArena, name)
		t.ask("lookAtArena", {spawns = env.arenas[name].spawnLocations or {}}, 10)
		t.wait(3) -- the obstacles need a moment to load
	end

	-- puts a car on every spawn of an arena the way a round does and looks where they are after some seconds
	-- returns a list of {spawn, problem}, or nil and the problem
	function t.carsOnSpawns(config, arena, seconds)
		local spawns = env.arenas[arena].spawnLocations or {}
		if #spawns == 0 then return nil, "the arena has no spawns" end
		local result, problem = t.ask("carsOnSpawns", {config = config, spawns = spawns, seconds = seconds}, #spawns * 2 + seconds + 30)
		if not result then return nil, problem end
		return result.problems or {}
	end

	return t
end

-- Running ----------------------------------------------------------------------------------------------
local function finishRun(reason)
	run.over = true
	run.waiting = nil
	run.report.status = ""
	run.report.stopped = reason
	run.env.cleanup()
	run.env.onChange()
	run.env.onFinish(run.report)
end

local function nextTest()
	run.index = run.index + 1
	run.test = run.tests[run.index]
	run.checks = 0
	run.waiting = nil
	if not run.test then
		finishRun(nil)
		return false
	end
	run.report.test = run.test.name
	run.report.status = ""
	local test, context = run.test, newContext(run.options, run.env)
	run.thread = coroutine.create(function() test.run(context) end)
	return true
end

local function resume(...) -- continues the test until it has to wait
	local values = table.pack(...)
	while true do
		local ok, request = coroutine.resume(run.thread, table.unpack(values, 1, values.n))
		if not ok then
			addResult(run.test.name, "the test itself broke: " .. tostring(request))
			request = nil
		end
		if type(request) ~= "table" then -- the test is over
			if run.checks == 0 then addResult(run.test.name, "didn't check anything") end
			if not nextTest() then return end
			values = table.pack()
		elseif request.call then
			values = table.pack(request.call(table.unpack(request.args, 1, request.args.n)))
		else
			run.waiting = request
			return
		end
	end
end

-- ids: the tests to run, nil for all of them. options: arena, class (nil for all of them), wait (seconds)
-- returns true, or false and the problem
function SumoTestRunner.start(ids, options, env)
	if SumoTestRunner.isRunning() then return false, "Tests are already running." end
	local tests = {}
	for _, id in ipairs(ids or {}) do
		local test = findTest(id)
		if not test then return false, "There is no test called " .. tostring(id) .. "." end
		table.insert(tests, test)
	end
	if not ids then
		for _, test in ipairs(SumoTests or {}) do table.insert(tests, test) end
	end
	if #tests == 0 then return false, "There are no tests to run." end
	if options.arena and not env.arenas[options.arena] then return false, "There is no arena called " .. tostring(options.arena) .. "." end
	if options.class and not env.classes[options.class] then return false, "There is no class called " .. tostring(options.class) .. "." end

	local wait = math.floor(math.max(MIN_WAIT, math.min(MAX_WAIT, tonumber(options.wait) or DEFAULT_WAIT)))
	options = {arena = options.arena, class = options.class, wait = wait}
	run = {
		tests = tests, options = options, env = env, index = 0,
		report = {arena = options.arena, class = options.class, wait = wait, passed = 0, failed = 0, status = "", results = {}, failures = {}},
	}
	nextTest()
	return true
end

function SumoTestRunner.tick() -- every second
	if not SumoTestRunner.isRunning() then return end
	local waiting = run.waiting
	if not waiting then
		resume()
	elseif waiting.wait then
		waiting.wait = waiting.wait - 1
		if waiting.wait > 0 then return end
		resume()
	else
		waiting.timeout = waiting.timeout - 1
		if waiting.timeout > 0 then return end
		resume(nil, "the game didn't answer")
	end
	if SumoTestRunner.isRunning() then run.env.onChange() end
end

function SumoTestRunner.reply(id, result, problem) -- the game finished an action
	if not SumoTestRunner.isRunning() or not run.waiting or run.waiting.reply ~= id or id == nil then return end
	if type(result) ~= "table" and not problem then problem = "the game sent an invalid answer" end
	if problem then result = nil end
	resume(result, problem)
	if SumoTestRunner.isRunning() then run.env.onChange() end
end

function SumoTestRunner.stop(reason)
	if SumoTestRunner.isRunning() then finishRun(reason or "stopped") end
end

function SumoTestRunner.menuState() -- a short version of the report, it is sent often
	local state = {tests = SumoTestRunner.list(), running = SumoTestRunner.isRunning()}
	local report = run and run.report
	if not report then return state end
	state.hasRun = true
	state.test, state.status, state.stopped = report.test, report.status, report.stopped
	state.passed, state.failed = report.passed, report.failed
	state.failures, state.recent = {}, {}
	for i = 1, math.min(#report.failures, MAX_FAILURES_SHOWN) do state.failures[i] = report.failures[i] end
	for i = #report.results, math.max(1, #report.results - MAX_RECENT + 1), -1 do table.insert(state.recent, report.results[i]) end
	return state
end
