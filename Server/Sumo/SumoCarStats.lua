-- Per-car sumo analytics: which car configs do best within their class.
-- Pure Lua (no BeamMP APIs) so it can be tested standalone, see tests/carStats_test.lua.
-- BeamMP loads every top-level .lua file of the plugin into one state, so Sumo.lua uses the global below.
--
-- stats shape: { [class] = { [configPath] = { rounds, wins, points, survivalSeconds } } }
-- round result: { class, config, player, won, points, survivalSeconds }

SumoCarStats = {}

function SumoCarStats.recordRound(stats, results)
	stats = stats or {}
	for _, result in ipairs(results) do
		stats[result.class] = stats[result.class] or {}
		local entry = stats[result.class][result.config]
		if not entry then
			entry = { rounds = 0, wins = 0, points = 0, survivalSeconds = 0 }
			stats[result.class][result.config] = entry
		end
		entry.rounds = entry.rounds + 1
		if result.won then entry.wins = entry.wins + 1 end
		entry.points = entry.points + (result.points or 0)
		entry.survivalSeconds = entry.survivalSeconds + (result.survivalSeconds or 0)
	end
	return stats
end

-- Rows for one class (or every class when class is nil), best first.
-- Configs with at least minRounds rounds rank above those with fewer, so one lucky win doesn't top the list.
function SumoCarStats.ranking(stats, class, minRounds)
	local rows = {}
	for className, configs in pairs(stats or {}) do
		if class == nil or className == class then
			for config, entry in pairs(configs) do
				local rounds = entry.rounds or 0
				if rounds > 0 then
					table.insert(rows, {
						class = className,
						config = config,
						rounds = rounds,
						wins = entry.wins or 0,
						winRate = (entry.wins or 0) / rounds,
						avgPoints = (entry.points or 0) / rounds,
						avgSurvival = (entry.survivalSeconds or 0) / rounds,
					})
				end
			end
		end
	end
	table.sort(rows, function(a, b)
		local aEnough, bEnough = a.rounds >= minRounds, b.rounds >= minRounds
		if aEnough ~= bEnough then return aEnough end
		if a.winRate ~= b.winRate then return a.winRate > b.winRate end
		if a.avgSurvival ~= b.avgSurvival then return a.avgSurvival > b.avgSurvival end
		if a.rounds ~= b.rounds then return a.rounds > b.rounds end
		return a.config < b.config
	end)
	return rows
end

-- The round's best car: a winner, else the most points, else the longest survival.
function SumoCarStats.bestOfRound(results)
	local best
	for _, result in ipairs(results) do
		if not best then
			best = result
		elseif (result.won and true or false) ~= (best.won and true or false) then
			if result.won then best = result end
		elseif (result.points or 0) ~= (best.points or 0) then
			if (result.points or 0) > (best.points or 0) then best = result end
		elseif (result.survivalSeconds or 0) > (best.survivalSeconds or 0) then
			best = result
		end
	end
	return best
end

function SumoCarStats.displayName(configPath)
	local name = configPath:gsub("^vehicles/", ""):gsub("%.pc$", "")
	return name
end

function SumoCarStats.formatRow(row, index)
	return string.format("%d. %s: %.0f%% wins (%d/%d), %.1f pts, %.0fs avg",
		index, SumoCarStats.displayName(row.config), row.winRate * 100, row.wins, row.rounds, row.avgPoints, row.avgSurvival)
end
