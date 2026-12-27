-- Tests for Server/Sumo/SumoMemeBoost.lua (passes Meme Pack boosts on) and the Meme Pack limits of the referee.
-- Run from the repository root: nvim -l tests/memeBoostServer_test.lua
local json = assert(vim and vim.json, "run with nvim -l")
local time, sent = 10, {}
Util = {JsonDecode = json.decode, JsonEncode = json.encode}
MP = {
	CreateTimer = function() return {GetCurrent = function() return time end} end,
	GetPlayers = function() return {[0] = "a", [1] = "b", [5] = "c"} end,
	TriggerClientEvent = function(id, name, data) table.insert(sent, {id = id, name = name, data = json.decode(data)}) end,
}
dofile("Server/Sumo/SumoMemeBoost.lua")
local B = SumoMemeBoost
local main = assert(io.open("Server/Sumo/Sumo.lua")):read("*a")
assert(main:find('\n%s*MP%.RegisterEvent%("sumoMemeBoost", "sumoMemeBoost"%)') and type(sumoMemeBoost) == "function", "listens to the clients")

local function message(extra)
	local m = {k = "honk", v = "1-0", x = 1, y = 2, z = 3, s = 8, r = 9}
	for k, value in pairs(extra or {}) do m[k] = value end
	return json.encode(m)
end

-- check
local e = assert(B.check(1, message(), "Meme Pack"))
assert(e.k == "honk" and e.s == 8 and e.r == 9 and e.x == 1, "a good one")
assert(B.check(1, message({s = 100, r = 100})).s == B.MAX_SHOVE, "within the limits")
assert(B.check(1, message({s = 100, r = 100})).r == B.MAX_RADIUS, "within the limits")
assert(B.check(1, message(), "Mini Class").s == 0, "a car from another class can't shove")
assert(B.check(1, message(), nil).s == 8, "outside a round it can (freeroam)")
assert(B.check(1, message({v = "2-0"})) == nil, "only for a car of the sender")
assert(B.check(1, message({v = "11-0"})) == nil and B.check(1, message({v = 10})) == nil, "really their car")
assert(B.check(1, message({k = "nuke"})) == nil, "a known boost")
assert(B.check(1, message({x = "1"})) == nil, "a position")
assert(B.check(1, "{broken") == nil and B.check(1, nil) == nil, "JSON")
assert(B.check(1, string.rep("x", 1000)) == nil, "not too long")
assert(B.check(1, message({s = "lots"})).s == 0, "a shove is a number")

-- passing it on
sumoMemeBoost(1, message())
assert(#sent == 2, "to everyone else")
for _, s in ipairs(sent) do assert(s.id ~= 1 and s.name == "sumoMemeBoost" and s.data.k == "honk" and s.data.v == "1-0", "not back to the sender") end
sent = {}
sumoMemeBoost(1, message())
assert(#sent == 0, "not twice within " .. B.MIN_GAP .. " s")
time = time + 0.5
sumoMemeBoost(1, message({k = "slam"}))
assert(#sent == 2, "again after a moment")
sent = {}
time = time + 1
sumoMemeBoost(1, "{broken")
time = time + 1
sumoMemeBoost(1, message())
assert(#sent == 2, "a broken message doesn't block the next one")
sent = {}
sumoPlayerCarClass = function(id) return id == 5 and "Mini Class" or "Meme Pack" end
sumoMemeBoost(5, message({v = "5-1"}))
assert(#sent == 2 and sent[1].data.s == 0 and sent[1].data.r == 0, "the round's class decides about the shove")

-- the referee lets the Meme Pack be fast
dofile("Server/Sumo/SumoReferee.lua")
local R = SumoReferee
local normal, memes = R.limits(nil, "Mini Class"), R.limits(nil, "Meme Pack")
assert(memes.topSpeed > normal.topSpeed and memes.boostSeconds > normal.boostSeconds, "its own fixed limits")
local slow = {}
for _ = 1, R.LEARN_SAMPLES do R.learn(slow, "Meme Pack", 20, 1) end
local learned = R.limits(slow, "Meme Pack")
assert(learned.learned and learned.topSpeed == R.CLASS_LIMITS["Meme Pack"].topSpeed and learned.boostSeconds == R.CLASS_LIMITS["Meme Pack"].boostSeconds,
	"never lower once learned")
local state = {}
R.motion(state, {x = 0, y = 0, z = 0, vx = 30, vy = 0, vz = 0}, 1, memes)
local fast = R.motion(state, {x = 0, y = 0, z = 0, vx = 30 + 14, vy = 0, vz = 0}, 1, memes) -- a sneeze at full speed
assert(not fast, "a sneeze at full speed isn't too fast")
assert(R.limits(nil, nil).topSpeed == R.TOP_SPEED, "no class, the normal limits")

print("memeBoostServer_test: all passed")
