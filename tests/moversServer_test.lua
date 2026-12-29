-- The server side of the moving arena parts. Run from the repository root with Neovim: nvim -l tests/moversServer_test.lua
local sent, time = {}, 50
MP = {
	CreateTimer = function() local from = 0 return {GetCurrent = function() return time - from end, Start = function() from = time end} end,
	TriggerClientEvent = function(...) table.insert(sent, {...}) end,
}
dofile("Server/Sumo/SumoMovers.lua")
local function good()
	return {parts = {
		{type = "arm", position = {1, 2, 3}, startAngle = -90, speedStart = 0.3, speedEnd = 0.55, speedUpTime = 240, note = "ignored"},
		{type = "lift", position = {1, 2, 3}, travel = 4, wait = 3, move = 4, phase = 7},
	}}
end
local parts = assert(SumoMovers.check(good()))
assert(#parts == 2 and parts[1].speedEnd == 0.55 and parts[1].note == nil and parts[2].phase == 7)

local function refused(change, why)
	local data = good()
	data = change(data) or data
	local result, reason = SumoMovers.check(data)
	assert(result == nil and type(reason) == "string", why)
end
refused(function() return "text" end, "not a table")
refused(function(d) d.parts = nil end, "no parts")
refused(function(d) d.parts[1].model = "covet" end, "a real car")
refused(function(d) d.parts[1].reach = -1 end, "a reach below 0")
SumoMovers.newRound(assert(SumoMovers.check({parts = {
	{type = "turntable", model = "sumo_x", reach = 32.5, position = {0, 0, 0}, startAngle = 0, speedStart = 0.1, speedEnd = 0.1, speedUpTime = 1},
	{type = "swing", model = "sumo_x", position = {500, 0, 12}, heading = 0, angle = 40, period = 6, phase = 0}}})))
assert(SumoMovers.canPush({x = 34, y = 0, z = 0}) and not SumoMovers.canPush({x = 40, y = 0, z = 0}) and not SumoMovers.canPush({x = 30, y = 0, z = 6}))
assert(SumoMovers.canPush({x = 505, y = 0, z = 0.5}), "a hammer hangs above the cars")
SumoMovers.newRound(nil)
refused(function(d) d.parts[1] = {type = "swing", position = {1, 2, 3}, heading = 0, angle = 40, period = 6, phase = 0} end, "a swing has no normal model")
assert(SumoMovers.check({parts = {{type = "swing", model = "sumo_x", position = {1, 2, 3}, heading = 0, angle = 40, period = 6, phase = 0}}}))
refused(function(d) d.parts = {} end, "empty")
refused(function(d) d.parts[1].type = "at" end, "unknown type")
refused(function(d) d.parts[1].type = nil end, "no type")
refused(function(d) d.parts[1] = 5 end, "part is a number")
refused(function(d) d.parts[2].position = nil end, "no position")
refused(function(d) d.parts[2].position = {1, "2", 3} end, "position is text")
refused(function(d) d.parts[2].position = {1, 2} end, "position without height")
refused(function(d) d.parts[2].move = 0 end, "would divide by zero")
refused(function(d) d.parts[1].speedUpTime = 0 end, "would divide by zero")
refused(function(d) d.parts[1].speedEnd = 0 / 0 end, "not a number")
refused(function(d) d.parts[1].speedEnd = nil end, "missing field")
refused(function(d) for _ = 1, 7 do table.insert(d.parts, d.parts[2]) end end, "9 parts")
assert(SumoMovers.check(nil) == nil)

local jaw = {type = "snap", model = "sumo_jaw", position = {0, 0, 0}, heading = 0, from = 50, to = 0, wait = 3, warn = 1, out = 0.4, hold = 1, back = 2, phase = 0,
	warnSound = "creak", crush = {from = {-5, -5, -1}, to = {5, 5, 4}}}
local checked = assert(SumoMovers.check({parts = {jaw}}))
assert(checked[1].windup == 4 and checked[1].warnSound == "creak" and checked[1].crush.to[3] == 4)
SumoMovers.newRound(checked)
assert(SumoMovers.canCrush({x = 8, y = 0, z = 0}) and not SumoMovers.canCrush({x = 12, y = 0, z = 0}) and not SumoMovers.canCrush({}))
SumoMovers.newRound(nil)
for name, bad in pairs({warnSound = "../x", windup = "1", crush = {from = {1, 2}}, out = 0}) do
	local copy = vim.deepcopy(jaw)
	copy[name] = bad
	assert(not SumoMovers.check({parts = {copy}}), name)
end

-- the line of the teeth in a crush box
local function rowOf(row) return {parts = {{type = "snap", model = "sumo_jaw", position = {0, 0, 0}, heading = 0, from = 50, to = 0, wait = 1, warn = 1, out = 0.5, hold = 1, back = 1, phase = 0,
	crush = {from = {-5, -5, -1}, to = {5, 5, 4}, row = row}}}} end
assert(SumoMovers.check(rowOf({{-3, 0}, {3, 0.5, 9}}))[1].crush.row[2][2] == 0.5 and #SumoMovers.check(rowOf({{-3, 0}, {3, 0.5, 9}}))[1].crush.row[2] == 2)
assert(SumoMovers.check(rowOf(nil))[1].crush.row == nil)
for _, bad in ipairs({{}, {{1, 2}}, {{1, 2}, {1}}, {{1, 2}, "x"}, "x"}) do assert(not SumoMovers.check(rowOf(bad))) end

-- what stands on a turntable
local function disc(things) return {parts = {{type = "turntable", model = "sumo_disc", position = {0, 0, 0}, startAngle = 0, speedStart = 0.2, speedEnd = 0.3, speedUpTime = 60, things = things}}} end
assert(SumoMovers.check(disc({{0, 0, 3, 9}, {7, 1, 1.8}}))[1].things[2][3] == 1.8)
assert(#SumoMovers.check(disc({{0, 0, 3, 9}}))[1].things[1] == 3, "only what we know")
for _, bad in ipairs({{}, {{1, 2}}, {{1, 2, 0}}, {{1, 2, "3"}}, "x", {5}}) do assert(not SumoMovers.check(disc(bad))) end

-- decor: only a shape that the clients move, with no physics object, so it has its own limit and never pushes or crushes
local wheel = {type = "roll", decor = true, shape = "/art/MovingPackAssets/Carousel_Wheel.dae", position = {0, 0, 0}, heading = 68,
	startAngle = 0, speedStart = 0.1, speedEnd = 0.1, speedUpTime = 1, model = "covet", reach = 5}
local cabin = vim.tbl_extend("force", wheel, {offset = {0, 13, 0}, upright = true})
local decorList = {wheel, cabin, vim.tbl_extend("force", jaw, {decor = true, shape = "/art/x.dae", model = nil})}
for _ = 1, 8 do table.insert(decorList, good().parts[2]) end
local withDecor = assert(SumoMovers.check({parts = decorList}), "8 parts and 3 decor")
assert(withDecor[1].decor and withDecor[1].shape == wheel.shape and withDecor[1].model == nil and withDecor[1].reach == nil)
assert(withDecor[2].upright and withDecor[2].offset[2] == 13 and withDecor[3].crush == nil and withDecor[3].warnSound == "creak")
local boulder = {type = "turntable", decor = true, shape = wheel.shape, position = {0, 0, 0}, offset = {40, 0, 0}, spin = -11, startAngle = 0, speedStart = 0.2, speedEnd = 0.2, speedUpTime = 1}
assert(SumoMovers.check({parts = {boulder}})[1].spin == -11, "a boulder rolls")
assert(not SumoMovers.check({parts = {vim.tbl_extend("force", boulder, {spin = 99})}}) and not SumoMovers.check({parts = {vim.tbl_extend("force", wheel, {spin = 2})}}))
SumoMovers.newRound(withDecor)
assert(not SumoMovers.canPush({x = 1, y = 0, z = 0}) and not SumoMovers.canCrush({x = 0, y = 0, z = 0}), "decor has no collision")
SumoMovers.newRound(nil)
table.insert(decorList, good().parts[2])
assert(not SumoMovers.check({parts = decorList}), "9 parts that cars touch, also next to decor")
local many = {}
for _ = 1, 25 do table.insert(many, wheel) end
assert(SumoMovers.check({parts = {unpack(many, 1, 24)}}) and not SumoMovers.check({parts = many}), "24 decor at most")
for name, bad in pairs({decor = "yes", shape = "/art/../x.dae", offset = {1, 2}, upright = 1}) do
	assert(not SumoMovers.check({parts = {vim.tbl_extend("force", wheel, {[name] = bad})}}), name)
end
assert(not SumoMovers.check({parts = {vim.tbl_extend("force", good().parts[2], {offset = {0, 0, 1}})}}), "offset is only for decor")
assert(not SumoMovers.check({parts = {vim.tbl_extend("force", wheel, {shape = false})}}), "decor needs a shape")

for time = -10, 5 do SumoMovers.tick(time) end
assert(#sent == 0, "an arena without parts sends nothing")
SumoMovers.newRound(parts)
assert(SumoMovers.start == 50 and SumoMovers.message(parts, true).start == 50, "they move from the moment the arena is there")
for time = -10, 5 do SumoMovers.tick(time) end
assert(#sent == 0 and SumoMovers.start == 50, "and GO changes nothing, or they would jump to other places")
SumoMovers.newRound(parts, "round")
assert(SumoMovers.start == nil and SumoMovers.message(parts, true, "round").start == nil, "or they wait for GO")
for time = -10, 5 do SumoMovers.tick(time) end
assert(#sent == 1 and sent[1][1] == -1 and sent[1][2] == "sumoMoversStart" and tonumber(sent[1][3]) == 51)
assert(SumoMovers.message(parts, true).start == 51)
-- outside its round an arena's parts move on the idle clock, unless they only move during rounds, or never
assert(SumoMovers.message(parts, false).start == SumoMovers.IDLE_START and SumoMovers.message(parts, false).parts == parts, "always, the default")
assert(SumoMovers.message(parts, false, "always").start == 0 and SumoMovers.message(parts, false, "nonsense").start == 0)
assert(SumoMovers.message(parts, false, "round").start == nil and SumoMovers.message(parts, true, "round").start == 51)
assert(SumoMovers.message(parts, true, "off").start == nil and SumoMovers.message(parts, false, "off").start == nil)
assert(SumoMovers.message(nil, true) == nil, "an arena without parts")

sent = {}
sumoMoverPing(3, "1234.5")
assert(sent[1][1] == 3 and sent[1][3] == "1234.5;50.000000")
for _, bad in ipairs({"", "abc", ("1"):rep(40), 5}) do sumoMoverPing(3, bad) end
assert(#sent == 1)

assert(SumoMovers.isPart('{"jbm":"sumo_arm","vcf":{}}') and SumoMovers.isPart('0:{"jbm": "sumo_lift"}'))
assert(not SumoMovers.isPart('{"jbm":"covet","vcf":{}}') and not SumoMovers.isPart(nil))
SumoMovers.newRound(parts, "round")
assert(SumoMovers.start == nil, "the next round has not started yet")
sent = {}
SumoMovers.newRound(parts, "off")
for t = -10, 5 do SumoMovers.tick(t) end
assert(#sent == 0 and SumoMovers.motion == "off", "parts that never move get no start")
SumoMovers.newRound(parts, "bad")
assert(SumoMovers.motion == "always")
assert(SumoMovers.canPush({x = 21, y = 2, z = 4}) and not SumoMovers.canPush({x = 24, y = 2, z = 4}) and not SumoMovers.canPush({x = 1, y = 2, z = -15}))
SumoMovers.newRound(nil)
assert(not SumoMovers.canPush({x = 1, y = 2, z = 3}))
assert(not SumoMovers.report("a", 3) and not SumoMovers.report("a", 3), "one player can't turn them off for all")
assert(SumoMovers.report("b", 3) and SumoMovers.broken and not SumoMovers.report("c", 3), "only told once")
SumoMovers.broken = nil
assert(SumoMovers.report("a", 1), "the only player")
local first = SumoMovers.now()
time = time + 700
assert(math.abs(SumoMovers.now() - first - 700) < 1e-6)
time = time + 5
assert(math.abs(SumoMovers.now() - first - 705) < 1e-6, "goes on after the timer was restarted")
assert(SumoMovers.message(parts, true) == nil)
print("moversServer_test: ok")
