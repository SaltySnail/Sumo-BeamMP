-- Passes the Meme Pack boosts (docs/superpowers/specs/2026-12-27-meme-pack-design.md) from the player who fired one
-- to everyone else, whose client shows it and, for a shockwave, shoves its own cars (lua/ge/extensions/SumoMemeBoost.lua).
-- Only what a boost can really do gets through: numbers within the limits, a car of the sender, a few per second, and
-- shockwaves during a round only from players in the Meme Pack (sumoPlayerCarClass from Sumo.lua).
-- BeamMP loads every top-level .lua file of the plugin into one state. Tests: tests/memeBoostServer_test.lua

SumoMemeBoost = {}

SumoMemeBoost.CLASS = "Meme Pack"
SumoMemeBoost.LABELS = {sneeze = true, boing = true, honk = true, hop = true, slam = true}
SumoMemeBoost.MAX_SHOVE = 12 -- m/s, as in the client
SumoMemeBoost.MAX_RADIUS = 14 -- m
SumoMemeBoost.MIN_GAP = 0.3 -- s between two messages of one player (a slam sends two)
SumoMemeBoost.MAX_DATA = 300 -- characters

local lastSent = {} -- [playerID] = time

local function finite(value) return type(value) == "number" and value == value and value > -math.huge and value < math.huge end
local function clamp(value, low, high) return math.min(math.max(value, low), high) end

local function now()
	SumoMemeBoost.timer = SumoMemeBoost.timer or MP.CreateTimer()
	return SumoMemeBoost.timer:GetCurrent()
end

-- The message to pass on, or nil and why not. class: the sender's car class this round, nil outside a round.
function SumoMemeBoost.check(playerID, data, class)
	if type(data) ~= "string" or #data > SumoMemeBoost.MAX_DATA then return nil, "too long" end
	local ok, event = pcall(Util.JsonDecode, data)
	if not ok then return nil, "not JSON" end
	if type(event) ~= "table" or not SumoMemeBoost.LABELS[event.k] then return nil, "not a boost" end
	if not finite(event.x) or not finite(event.y) or not finite(event.z) then return nil, "no position" end
	if type(event.v) ~= "string" or event.v:match("^(%d+)%-%d+$") ~= tostring(playerID) then return nil, "not their car" end
	local shove, radius = tonumber(event.s) or 0, tonumber(event.r) or 0
	if not finite(shove) or not finite(radius) then shove, radius = 0, 0 end
	if class and class ~= SumoMemeBoost.CLASS then shove, radius = 0, 0 end -- a label can't hurt, a shove from a normal car can
	return {k = event.k, v = event.v, x = event.x, y = event.y, z = event.z,
		s = clamp(shove, 0, SumoMemeBoost.MAX_SHOVE), r = clamp(radius, 0, SumoMemeBoost.MAX_RADIUS)}
end

function sumoMemeBoost(playerID, data)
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

MP.RegisterEvent("sumoMemeBoost", "sumoMemeBoost")
