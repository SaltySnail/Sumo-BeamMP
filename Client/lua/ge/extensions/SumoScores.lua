-- The scoreboard of the ctrl+s menu: the total scores the server keeps, highest first, with your own row highlighted.
-- The server sends them (setSumoScoreboard, Server/Sumo/Sumo.lua sendSumoScoreboard) whenever they change: after a round,
-- when a player joins or leaves and when an admin locks or unlocks the scores. The menu (ui/modules/apps/SumoMenu)
-- gets them as 'sumoScoreboardState'. Kept out of Sumo.lua, which is close to Lua's limit of 200 local variables.
-- Tests: tests/menuScoreboard_test.lua
local M = {}

local board -- the last scoreboard from the server, nil until it arrives
local asked = false -- asked the server for it once

local function myName()
	return MPConfig and MPConfig.getNickname and MPConfig.getNickname() or ""
end

-- {locked, scoring, rows = {{name, score, online}}} -> what the menu shows. Equal scores share a rank (1, 2, 2, 4).
function M.build(data, me)
	data = type(data) == "table" and data or {}
	local rows = {}
	for _, row in ipairs(type(data.rows) == "table" and data.rows or {}) do
		if type(row) == "table" and row.name ~= nil then
			table.insert(rows, {name = tostring(row.name), score = tonumber(row.score) or 0, online = row.online ~= false})
		end
	end
	table.sort(rows, function(a, b) -- the server sorts them already, this keeps the ranks right if it ever doesn't
		if a.score ~= b.score then return a.score > b.score end
		return a.name < b.name
	end)
	local myRank
	for i, row in ipairs(rows) do
		row.rank = (i > 1 and rows[i - 1].score == row.score) and rows[i - 1].rank or i
		row.me = row.name == me
		if row.me then myRank = row.rank end
	end
	return {loaded = data.rows ~= nil, locked = data.locked == true, scoring = data.scoring ~= false, me = me, myRank = myRank,
		rows = rows}
end

local function push()
	guihooks.trigger('sumoScoreboardState', M.build(board, myName()))
end

function M.setSumoScoreboard(data) -- JSON from the server
	local ok, decoded = pcall(jsonDecode, data or "")
	if not ok or type(decoded) ~= "table" then return end
	board = decoded
	push()
end

function M.requestState() -- the menu opened
	if not board and not asked and TriggerServerEvent then
		asked = true
		TriggerServerEvent("requestSumoScoreboard", "")
	end
	push()
end

function M.onClientEndMission() -- left the server (or the map): the next one has its own scores
	board, asked = nil, false
end

if MPGameNetwork then AddEventHandler("setSumoScoreboard", M.setSumoScoreboard) end

return M
