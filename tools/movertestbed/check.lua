-- Judges a run of tools/movertestbed/run-test.ps1: the samples the bot took with tools/movertestbed/probe.lua, the logs
-- of the server and the bots, and the scores. Prints a PASS, FAIL or SKIP line per check.
--
--   nvim -l tools/movertestbed/check.lua spots <moving.json> [<spots.json>]   the spots for test cars, as JSON
--   nvim -l tools/movertestbed/check.lua check <run folder>                    exits with 1 when a check failed
--
-- A spots file (tools/movertestbed/spots/<arena>.json) says where to park a test car per part and what it should do
-- to the car; arenas without one get a car on every lift and in front of every arm. Tests: tests/moverCheck_test.lua
local here = (debug.getinfo(1, "S").source:sub(2):gsub("\\", "/"))
local root = here:match("^(.*)/tools/movertestbed/[^/]*$") or "."
local path = dofile(root .. "/Client/lua/common/sumoMoverPath.lua")

local M = {}
local abs, sqrt, atan2 = math.abs, math.sqrt, math.atan2 or math.atan

M.STATE_MARGIN = {lift = 0.15, slide = 0.15, arm = 0.05, turntable = 0.05, swing = 0.05} -- m or rad from sumoMoverPath
M.STATE_LAG = 0.1 -- s the part may be behind, on top of that
M.BODY_MARGIN = 0.6 -- m between where the nodes are and where the state says they belong
M.SHARE = 0.9 -- of the samples that have to be within those margins
M.MIN_SAMPLES = 5
M.SETTLE = 2 -- s a test car gets to land before it is measured
M.ON_PART = 4 -- m a car may wander off while its height or heading is measured
M.LIFT_SHARE, M.SLIDE_SHARE = 0.6, 0.5 -- of the travel a car has to go along
M.ARM_REACH, M.KNOCK = 10, 2 -- m from the hub a car is parked, and how far it must be shoved
M.ARM_AHEAD = math.rad(70) -- where it is parked: ahead of the arm, which turns counterclockwise
-- referee findings that mean that something moved a car in a way no car can, which parts must never cause
M.REFEREE_BAD = {"probably a teleport", "m/s %(%d+ km/h%), the fastest normal", "without moving, collisions off", "drove through"}

local function at(part, t) return path.at(part, t) end

-- The test cars: one per part with a spot in the arena's spots file, else one on every lift and in front of every arm
function M.spots(parts, file)
	local out = {}
	local given = {}
	for _, car in ipairs(type(file) == "table" and file.cars or {}) do given[car.part] = car end
	for i, part in ipairs(parts) do
		local car = given[i]
		local p = part.position
		if not car and part.type == "lift" then
			car = {part = i, position = {p[1], p[2], p[3] + at(part, nil) + 0.6}, heading = 0, expect = "lifted", amount = M.LIFT_SHARE * part.travel}
		elseif not car and part.type == "arm" then
			local a = at(part, nil) + M.ARM_AHEAD
			car = {part = i, position = {p[1] + M.ARM_REACH * math.cos(a), p[2] + M.ARM_REACH * math.sin(a), p[3] + 0.5}, heading = math.deg(a) + 90, expect = "knocked", amount = M.KNOCK}
		end
		if car then
			local copy = {}
			for k, v in pairs(car) do copy[k] = v end
			copy.name = copy.name or string.format("part%d-%s", i, part.type)
			table.insert(out, copy)
		end
	end
	return out
end

local function partNames(parts, i) return string.format("part %d (%s)", i, parts[i].type) end

local function rotate(x, y, cx, cy, a)
	local c, s = math.cos(a), math.sin(a)
	return cx + (x - cx) * c - (y - cy) * s, cy + (x - cx) * s + (y - cy) * c
end

-- Where a point of the part that was at `from` (with the part at state0) is with the part at state
function M.carry(part, from, state0, state)
	local d = state - state0
	local x, y, z = from[1], from[2], from[3]
	local p = part.position
	if part.type == "lift" then return {x, y, z + d} end
	if part.type == "slide" then
		local h = math.rad(part.heading or 0)
		return {x + d * math.cos(h), y + d * math.sin(h), z}
	end
	if path.TURNS[part.type] then
		x, y = rotate(x, y, p[1], p[2], d)
		return {x, y, z}
	end
	-- swing: around the horizontal axis through the position that points to the heading, right-handed
	local h = math.rad(part.heading or 0)
	local ux, uy = math.cos(h), math.sin(h)
	local rx, ry, rz = x - p[1], y - p[2], z - p[3]
	local along = rx * ux + ry * uy
	local sx, sy = -uy, ux -- the model's y in the world
	local across = rx * sx + ry * sy
	local c, s = math.cos(d), math.sin(d)
	local a2, z2 = across * c - rz * s, across * s + rz * c
	return {p[1] + along * ux + a2 * sx, p[2] + along * uy + a2 * sy, p[3] + z2}
end

local function distance(a, b) return sqrt((a[1] - b[1]) ^ 2 + (a[2] - b[2]) ^ 2 + (a[3] - b[3]) ^ 2) end
local function flat(a, b) return sqrt((a[1] - b[1]) ^ 2 + (a[2] - b[2]) ^ 2) end

local function stateError(part, state, expected)
	if path.TURNS[part.type] then return abs(path.turn(expected, state)) end
	return abs(state - expected)
end

local function list(t) return type(t) == "table" and t or {} end

-- run: {parts, spots, samples = {{phase = "round" or "after", sample = probe's sample}}, spawned, serverLog, botLogs = {name = text},
--       bots = {names}, scoresBefore, scoresAfter}. Returns {{status = "PASS", "FAIL" or "SKIP", name, detail}}
function M.analyse(run)
	local results = {}
	local function add(status, name, detail) table.insert(results, {status = status, name = name, detail = detail or ""}) end
	local parts, samples = run.parts or {}, {}
	local after = {}
	for _, s in ipairs(run.samples or {}) do
		if type(s.sample) == "table" then table.insert(s.phase == "after" and after or samples, s.sample) end
	end
	local bots = {}
	for _, name in ipairs(list(run.bots)) do bots[name] = true end

	-- the start of the parts, as the server sent it
	local start
	for _, s in ipairs(samples) do
		if s.start then
			if start and abs(start - s.start) > 1e-3 then add("FAIL", "start time", string.format("changed from %.3f to %.3f during the round", start, s.start)) end
			start = start or s.start
		end
	end
	add(start and "PASS" or "FAIL", "start time", start and string.format("server time %.3f", start) or "the bot never got sumoMoversStart")

	-- every part is there, and BeamMP doesn't know them
	local best = 0
	local seenIndex = {}
	for _, s in ipairs(samples) do
		local here = {}
		for _, p in ipairs(list(s.parts)) do if p.index then here[p.index] = true seenIndex[p.index] = true end end
		local n = 0
		for _ in pairs(here) do n = n + 1 end
		best = math.max(best, n)
	end
	local missing = {}
	for i = 1, #parts do if not seenIndex[i] then table.insert(missing, partNames(parts, i)) end end
	add(#parts > 0 and #missing == 0 and "PASS" or "FAIL", "parts spawn", #missing == 0 and string.format("all %d, at most %d at once", #parts, best) or ("never seen: " .. table.concat(missing, ", ")))
	local registered = {}
	for _, s in ipairs(samples) do
		local partIds = {}
		for _, p in ipairs(list(s.parts)) do
			partIds[p.id] = true
			if p.serverID then registered[p.model .. " has server id " .. tostring(p.serverID)] = true end
		end
		for _, v in ipairs(list(s.mp)) do
			if partIds[v.id] or tostring(v.jbeam or ""):find("^sumo_") then registered[tostring(v.jbeam or v.id) .. " of " .. v.owner .. " is a BeamMP vehicle"] = true end
		end
	end
	local reg = {}
	for text in pairs(registered) do table.insert(reg, text) end
	table.sort(reg)
	add(#reg == 0 and "PASS" or "FAIL", "parts hidden from BeamMP", #reg == 0 and "no part is a BeamMP vehicle" or table.concat(reg, "; "))

	-- every part follows its path, and its nodes follow its state
	for i, part in ipairs(parts) do
		local name = partNames(parts, i)
		local answers = {}
		for _, s in ipairs(samples) do
			for _, p in ipairs(list(s.parts)) do
				if p.index == i and p.state and p.clock and p.center then table.insert(answers, p) end
			end
		end
		if #answers < M.MIN_SAMPLES or not start then
			add("FAIL", name .. " follows its path", string.format("only %d answers from the part%s", #answers, start and "" or ", no start time"))
		else
			local good, total, worst, lo, hi, elo, ehi = 0, 0, 0, math.huge, -math.huge, math.huge, -math.huge
			for _, p in ipairs(answers) do
				local t = p.clock - start
				local expected, speed = at(part, t >= 0 and t or nil)
				local margin = (M.STATE_MARGIN[part.type] or 0.1) + abs(speed or 0) * M.STATE_LAG
				local err = stateError(part, p.state, expected)
				total = total + 1
				if err <= margin then good = good + 1 end
				worst = math.max(worst, err)
				if t >= 0 then
					lo, hi, elo, ehi = math.min(lo, p.state), math.max(hi, p.state), math.min(elo, expected), math.max(ehi, expected)
				end
			end
			local moved, shouldMove = hi - lo, ehi - elo
			local ok = good >= M.SHARE * total and shouldMove > 0 and moved >= 0.5 * shouldMove
			add(ok and "PASS" or "FAIL", name .. " follows its path", string.format("%d of %d answers within margin, worst %.3f; moved %.2f of %.2f expected",
				good, total, worst, moved > -math.huge and moved or 0, shouldMove > -math.huge and shouldMove or 0))
			local first = answers[1]
			local bodyGood, bodyWorst = 0, 0
			for _, p in ipairs(answers) do
				local err = distance(M.carry(part, first.center, first.state, p.state), p.center)
				if err <= M.BODY_MARGIN then bodyGood = bodyGood + 1 end
				bodyWorst = math.max(bodyWorst, err)
			end
			add(bodyGood >= M.SHARE * #answers and "PASS" or "FAIL", name .. " body follows its state",
				string.format("%d of %d within %.1f m, worst %.2f m", bodyGood, #answers, M.BODY_MARGIN, bodyWorst))
		end
	end

	-- the test cars
	local spawnErrors = {}
	for _, s in ipairs(list(run.spawned)) do if s.error then spawnErrors[s.name] = s.error end end
	for _, spot in ipairs(list(run.spots)) do
		local name = "car " .. spot.name .. " " .. (spot.expect or "?")
		local track = {}
		for _, s in ipairs(samples) do
			for _, c in ipairs(list(s.cars)) do
				if c.spot == spot.name and c.pos and c.dir and s.serverTime then table.insert(track, {t = s.serverTime, pos = c.pos, yaw = atan2(c.dir[2], c.dir[1])}) end
			end
		end
		if spawnErrors[spot.name] then
			add("FAIL", name, "did not spawn: " .. spawnErrors[spot.name])
		elseif #track == 0 then
			add("FAIL", name, "never seen")
		else
			local from = math.max(track[1].t + M.SETTLE, start or -math.huge)
			local base
			local shift, zlo, zhi, turned, yaw = 0, math.huge, -math.huge, 0, nil
			for _, point in ipairs(track) do
				if point.t >= from then
					base = base or point
					local away = flat(point.pos, base.pos)
					shift = math.max(shift, away)
					if away <= M.ON_PART then
						zlo, zhi = math.min(zlo, point.pos[3]), math.max(zhi, point.pos[3])
						if yaw then turned = turned + path.turn(yaw, point.yaw) end
						yaw = point.yaw
					end
				end
			end
			if not base then
				add("FAIL", name, "no sample after it landed")
			else
				local kind, amount = spot.expect, spot.amount or 0
				local value, unit
				if kind == "lifted" or kind == "tilted" then value, unit = zhi - zlo, "m up and down"
				elseif kind == "turned" then value, unit = abs(math.deg(turned)), "degrees turned"
				else value, unit = shift, "m moved" end
				add(value >= amount and "PASS" or "FAIL", name, string.format("%.2f %s (needs %.2f) in %.0f s", value, unit, amount, track[#track].t - base.t))
			end
		end
	end

	-- parts never count as players: in the round, the spectate list and the scores
	local known = {}
	for name in pairs(bots) do known[name] = true end
	for _, s in ipairs(samples) do
		if s.me then known[s.me] = true end
		for _, v in ipairs(list(s.mp)) do if v.owner ~= "" then known[v.owner] = true end end
	end
	local strangers = {}
	local sawPlayers = false
	for _, s in ipairs(samples) do
		for _, key in ipairs({"players", "spectate"}) do
			for _, name in ipairs(list(s[key])) do
				sawPlayers = true
				if not known[name] or name:find("^sumo_") then strangers[key .. ": " .. name] = true end
			end
		end
	end
	local before, scoreStrangers = type(run.scoresBefore) == "table" and run.scoresBefore or {}, {}
	for name in pairs(type(run.scoresAfter) == "table" and run.scoresAfter or {}) do
		if before[name] == nil and (not known[name] or name:find("^sumo_")) then strangers["scores: " .. name] = true end
	end
	local odd = {}
	for text in pairs(strangers) do table.insert(odd, text) end
	table.sort(odd)
	if not sawPlayers then add("FAIL", "parts are no players", "the bot never saw the round's players")
	else add(#odd == 0 and "PASS" or "FAIL", "parts are no players", #odd == 0 and "players, spectate list and new scores only have real players" or table.concat(odd, ", ")) end

	-- the server's log
	local log = run.serverLog or ""
	local serverBad, refereeBad, refereeOther = {}, {}, {}
	for line in log:gmatch("[^\r\n]+") do
		if line:find("A moving arena part arrived as a car", 1, true) or line:find("moving.json of arena .- is not used") then table.insert(serverBad, line) end
		if line:find("[referee", 1, true) then
			local bad = false
			for _, pattern in ipairs(M.REFEREE_BAD) do if line:find(pattern) then bad = true end end
			table.insert(bad and refereeBad or refereeOther, line)
		end
	end
	add(#serverBad == 0 and "PASS" or "FAIL", "server log", #serverBad == 0 and "no part arrived as a car, moving.json was used" or table.concat(serverBad, " | "))
	add(#refereeBad == 0 and "PASS" or "FAIL", "referee", #refereeBad == 0 and string.format("no impossible movement (%d other findings)", #refereeOther) or table.concat(refereeBad, " | "))

	-- the bots' logs
	for name, text in pairs(run.botLogs or {}) do
		local errors = {}
		for line in text:gmatch("[^\r\n]+") do
			if line:find("GameEngineLua:Exception", 1, true) or (line:find("|E|", 1, true) and line:find("SumoMovers", 1, true)) then table.insert(errors, line) end
		end
		local shown = {}
		for k = 1, math.min(3, #errors) do shown[k] = errors[k] end
		add(#errors == 0 and "PASS" or "FAIL", "no Lua errors in " .. name .. "'s beamng.log", #errors == 0 and "" or (#errors .. " errors: " .. table.concat(shown, " | ")))
	end

	-- after the round
	local last = after[#after]
	if not last then
		add("FAIL", "parts cleaned up", "no sample after the round")
	else
		local left, cars = #list(last.parts), 0
		for _, c in ipairs(list(last.cars)) do if c.spot then cars = cars + 1 end end
		add(left == 0 and "PASS" or "FAIL", "parts cleaned up", left == 0 and "no part left after the round" or (left .. " parts still there after the round"))
		add(cars == 0 and "PASS" or "FAIL", "test cars removed", cars == 0 and "" or (cars .. " test cars still there"))
	end
	return results
end

function M.print(results)
	local failed, counts = 0, {PASS = 0, FAIL = 0, SKIP = 0}
	for _, r in ipairs(results) do
		print(string.format("%s  %s%s", r.status, r.name, r.detail ~= "" and (": " .. r.detail) or ""))
		counts[r.status] = (counts[r.status] or 0) + 1
		if r.status == "FAIL" then failed = failed + 1 end
	end
	print(string.format("\n%s: %d passed, %d failed", failed == 0 and "PASSED" or "FAILED", counts.PASS, counts.FAIL))
	return failed == 0
end

-- Reading a run folder: only with Neovim (vim.json)
local function read(file)
	local f = io.open(file, "rb")
	if not f then return nil end
	local text = f:read("*a")
	f:close()
	return text
end

local function decode(text)
	if not text or text == "" then return nil end
	local ok, value = pcall(vim.json.decode, (text:gsub("^\239\187\191", "")), {luanil = {object = true, array = true}})
	return ok and value or nil
end

function M.loadRun(folder)
	local run = decode(read(folder .. "/run.json")) or {}
	run.parts = (decode(read(folder .. "/moving.json")) or {}).parts
	run.spots = decode(read(folder .. "/spots.json")) or {}
	local spawned = decode(read(folder .. "/spawned.json"))
	run.spawned = spawned and spawned.result or {}
	run.samples = {}
	local names = vim.fn.readdir(folder .. "/samples")
	table.sort(names)
	for _, file in ipairs(names) do
		local answer = decode(read(folder .. "/samples/" .. file))
		if answer and answer.ok then table.insert(run.samples, {phase = file:find("after") and "after" or "round", sample = answer.result}) end
	end
	run.serverLog = read(folder .. "/server.log") or ""
	run.botLogs = {}
	for _, file in ipairs(vim.fn.readdir(folder)) do
		local bot = file:match("^beamng%-(.+)%.log$")
		if bot then run.botLogs[bot] = read(folder .. "/" .. file) or "" end
	end
	run.scoresBefore = decode(read(folder .. "/scores-before.json"))
	run.scoresAfter = decode(read(folder .. "/scores-after.json"))
	return run
end

function M.main(args)
	if args[1] == "spots" then
		local moving = decode(read(args[2]))
		if not moving or type(moving.parts) ~= "table" then
			io.stderr:write("can't read the parts in " .. tostring(args[2]) .. "\n")
			os.exit(2)
		end
		io.write(vim.json.encode(M.spots(moving.parts, args[3] and decode(read(args[3])))))
		return
	elseif args[1] == "check" then
		os.exit(M.print(M.analyse(M.loadRun(args[2]))) and 0 or 1)
	end
	io.stderr:write("usage: nvim -l tools/movertestbed/check.lua spots <moving.json> [<spots.json>] | check <run folder>\n")
	os.exit(2)
end

if arg and arg[0] and arg[0]:gsub("\\", "/"):find("tools/movertestbed/check%.lua$") then M.main(arg) end

return M
