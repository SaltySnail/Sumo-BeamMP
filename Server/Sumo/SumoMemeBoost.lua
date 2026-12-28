-- Passes the Meme Pack boosts (docs/superpowers/specs/2026-12-27-meme-pack-design.md) and the Superhero Pack powers
-- (docs/superpowers/specs/2026-12-27-superhero-pack-design.md) from the player who fired one to everyone else, whose
-- client shows it and, for a shockwave, shoves its own cars (lua/ge/extensions/SumoMemeBoost.lua).
-- Only what a boost can really do gets through: numbers within the limits, a car of the sender, a few per second, and
-- shockwaves during a round only from players in the class the boost belongs to (sumoPlayerCarClass from Sumo.lua).
-- BeamMP loads every top-level .lua file of the plugin into one state. Tests: tests/memeBoostServer_test.lua

SumoMemeBoost = {}

SumoMemeBoost.CLASS = "Meme Pack"
SumoMemeBoost.HERO_CLASS = "Superhero Pack"
-- label -> the class whose cars may shove with it
SumoMemeBoost.LABELS = {
	sneeze = "Meme Pack", boing = "Meme Pack", honk = "Meme Pack", hop = "Meme Pack", slam = "Meme Pack",
	dash = "Superhero Pack", leap = "Superhero Pack", pound = "Superhero Pack", coil = "Superhero Pack",
	grapple = "Superhero Pack", updraft = "Superhero Pack",
}
SumoMemeBoost.MAX_SHOVE = 12 -- m/s, as in the client
SumoMemeBoost.MAX_RADIUS = 14 -- m
SumoMemeBoost.MAX_PULL = 12 -- m/s
SumoMemeBoost.MAX_LIFT = 8 -- m/s
SumoMemeBoost.MAX_CONE = 180 -- degrees to each side of the nose, 180 is all round
SumoMemeBoost.MIN_GAP = 0.3 -- s between two messages of one player (a slam sends two)
SumoMemeBoost.MAX_DATA = 400 -- characters

local lastSent = {} -- [playerID] = time

local function finite(value) return type(value) == "number" and value == value and value > -math.huge and value < math.huge end
local function clamp(value, low, high) return math.min(math.max(value, low), high) end
local function limited(value, high)
	value = tonumber(value)
	return finite(value) and clamp(value, 0, high) or 0
end

local function now()
	SumoMemeBoost.timer = SumoMemeBoost.timer or MP.CreateTimer()
	return SumoMemeBoost.timer:GetCurrent()
end

-- The message to pass on, or nil and why not. class: the sender's car class this round, nil outside a round.
function SumoMemeBoost.check(playerID, data, class)
	if type(data) ~= "string" or #data > SumoMemeBoost.MAX_DATA then return nil, "too long" end
	local ok, event = pcall(Util.JsonDecode, data)
	if not ok then return nil, "not JSON" end
	if type(event) ~= "table" or type(event.k) ~= "string" or not SumoMemeBoost.LABELS[event.k] then return nil, "not a boost" end
	if not finite(event.x) or not finite(event.y) or not finite(event.z) then return nil, "no position" end
	if type(event.v) ~= "string" or event.v:match("^(%d+)%-%d+$") ~= tostring(playerID) then return nil, "not their car" end
	local out = {k = event.k, v = event.v, x = event.x, y = event.y, z = event.z,
		s = limited(event.s, SumoMemeBoost.MAX_SHOVE), r = limited(event.r, SumoMemeBoost.MAX_RADIUS),
		p = limited(event.p, SumoMemeBoost.MAX_PULL), l = limited(event.l, SumoMemeBoost.MAX_LIFT),
		c = limited(event.c, SumoMemeBoost.MAX_CONE)}
	local dx, dy = tonumber(event.dx), tonumber(event.dy)
	local flat = finite(dx) and finite(dy) and math.sqrt(dx * dx + dy * dy) or 0
	if flat >= 0.1 then
		out.dx, out.dy = dx / flat, dy / flat
	elseif out.c > 0 and out.c < 180 then
		out.s, out.p = 0, 0 -- a cone that faces nowhere
	end
	-- a label can't hurt, a shove from a car of another class can
	if class and class ~= SumoMemeBoost.LABELS[event.k] then out.s, out.r, out.p, out.l = 0, 0, 0, 0 end
	return out
end

function sumoMemeBoost(playerID, data) -- registered in Sumo.lua, like every event
	local time = now()
	if lastSent[playerID] and time - lastSent[playerID] < SumoMemeBoost.MIN_GAP then return end
	local class = sumoPlayerCarClass and sumoPlayerCarClass(playerID) or nil
	local event = SumoMemeBoost.check(playerID, data, class)
	if not event then return end
	lastSent[playerID] = time
	local message = Util.JsonEncode(event)
	for id in pairs(MP.GetPlayers() or {}) do
		if id ~= playerID then MP.TriggerClientEvent(id, "sumoMemeBoost", message) end
	end
end
