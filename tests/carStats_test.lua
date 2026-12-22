-- Tests for Server/Sumo/SumoCarStats.lua. Run from the repository root with any Lua 5.3 interpreter:
--   lua tests/carStats_test.lua
dofile("Server/Sumo/SumoCarStats.lua")
local S = SumoCarStats

local COVET = "vehicles/covet/EVENTS_Covet_Sumo.pc"
local MIRAMAR = "vehicles/miramar/EVENTS_Mirmar_Sumo.pc"
local LANSDALE = "vehicles/lansdale/OldSchoolAmericansSumoSpecLandsdale.pc"

local function result(class, config, player, won, points, survival)
	return { class = class, config = config, player = player, won = won, points = points, survivalSeconds = survival }
end

-- recordRound accumulates per class and config
do
	local stats = S.recordRound(nil, {
		result("Mini Class", COVET, "a", true, 3, 120),
		result("Mini Class", MIRAMAR, "b", false, 1, 40),
	})
	stats = S.recordRound(stats, { result("Mini Class", COVET, "c", false, 2, 60) })
	local covet = stats["Mini Class"][COVET]
	assert(covet.rounds == 2, "rounds")
	assert(covet.wins == 1, "wins")
	assert(covet.points == 5, "points")
	assert(covet.survivalSeconds == 180, "survival")
	assert(stats["Mini Class"][MIRAMAR].rounds == 1, "miramar rounds")
end

-- ranking: configs with enough rounds come first, then win rate; class filter works
do
	local stats = {
		["Mini Class"] = {
			[COVET] = { rounds = 5, wins = 3, points = 12, survivalSeconds = 475 },
			[MIRAMAR] = { rounds = 1, wins = 1, points = 4, survivalSeconds = 300 },
		},
		["Old School Americans"] = {
			[LANSDALE] = { rounds = 6, wins = 1, points = 6, survivalSeconds = 360 },
		},
	}
	local rows = S.ranking(stats, "Mini Class", 5)
	assert(#rows == 2, "class filter")
	assert(rows[1].config == COVET, "enough rounds ranks first")
	assert(rows[1].winRate == 0.6, "win rate")
	assert(rows[1].avgPoints == 2.4, "avg points")
	assert(rows[1].avgSurvival == 95, "avg survival")
	assert(rows[2].config == MIRAMAR, "too few rounds ranks after")

	local all = S.ranking(stats, nil, 5)
	assert(#all == 3, "all classes")
	assert(all[1].config == COVET and all[2].config == LANSDALE and all[3].config == MIRAMAR, "all classes order")

	assert(#S.ranking(stats, "Unknown", 5) == 0, "unknown class")
	assert(#S.ranking({}, nil, 5) == 0, "empty stats")
end

-- bestOfRound: winner, else most points, ties broken by survival; empty -> nil
do
	local best = S.bestOfRound({
		result("Mini Class", COVET, "a", false, 5, 200),
		result("Mini Class", MIRAMAR, "b", true, 1, 100),
	})
	assert(best.player == "b", "winner first")

	best = S.bestOfRound({
		result("Mini Class", COVET, "a", false, 2, 50),
		result("Mini Class", MIRAMAR, "b", false, 2, 80),
		result("Mini Class", LANSDALE, "c", false, 1, 300),
	})
	assert(best.player == "b", "most points then survival")

	assert(S.bestOfRound({}) == nil, "empty round")
end

-- display strings
do
	assert(S.displayName(COVET) == "covet/EVENTS_Covet_Sumo", "displayName")
	local row = { config = COVET, rounds = 5, wins = 3, winRate = 0.6, avgPoints = 2.4, avgSurvival = 95 }
	local text = S.formatRow(row, 1)
	assert(text == "1. covet/EVENTS_Covet_Sumo: 60% wins (3/5), 2.4 pts, 95s avg", "formatRow: " .. text)
end

print("all car stats tests passed")
