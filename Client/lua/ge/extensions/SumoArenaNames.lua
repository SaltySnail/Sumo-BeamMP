-- The names of the arenas as players see them. An arena's key in arenas.json (WreckingYard) is also its folder, picture,
-- scores and disabled.json entry, so it never changes; the "name" field of its entry ("Scrapyard") is what is shown.
-- Without one, the key split into words is shown ("Wrecking Yard").
-- The same file is Server/Sumo/SumoArenaNames.lua (BeamMP loads it into one state with Sumo.lua, which uses the global)
-- and the client extension Client/lua/ge/extensions/SumoArenaNames.lua. tests/arenaNames_test.lua checks they are equal.
-- Pure Lua apart from save(), which only the client's game can run.

local M = {}

M.MAX_LENGTH = 40 -- bytes

local function tidy(text) -- spaces only between words
	text = text:gsub("%s+", " ")
	text = text:gsub("^ ", "")
	text = text:gsub(" $", "")
	return text
end

-- "WreckingYard" -> "Wrecking Yard", "JackOLantern" -> "Jack O Lantern", "arena_2b" -> "arena 2 b"
function M.split(key)
	local text = tostring(key or "")
	text = text:gsub("[_%-]+", " ")
	text = text:gsub("(%l)(%u)", "%1 %2")
	text = text:gsub("(%u)(%u%l)", "%1 %2")
	text = text:gsub("(%a)(%d)", "%1 %2")
	text = text:gsub("(%d)(%a)", "%1 %2")
	return tidy(text)
end

-- A name typed in the arena editor as it is stored: no control characters or extra spaces, at most MAX_LENGTH bytes.
-- nil when nothing is left, or when it isn't text.
function M.clean(name)
	if type(name) ~= "string" then return nil end
	name = tidy(name:gsub("%c", " "))
	if #name > M.MAX_LENGTH then
		name = name:sub(1, M.MAX_LENGTH)
		name = name:gsub("[\192-\255][\128-\191]*$", "") -- don't keep half a letter
		name = tidy(name)
	end
	if name == "" then return nil end
	return name
end

-- The name of an arena: its own when its entry of arenas.json has one, otherwise its key in words.
function M.get(key, entry)
	return type(entry) == "table" and M.clean(entry.name) or M.split(key)
end

-- key -> name of every arena in a decoded arenas.json
function M.all(arenas)
	local names = {}
	if type(arenas) ~= "table" then return names end
	for key, entry in pairs(arenas) do
		if type(key) == "string" then names[key] = M.get(key, entry) end
	end
	return names
end

-- From the arena editor of the admin menu (client only): an empty name goes back to the key in words.
function M.save(arena, name)
	if type(arena) ~= "string" or not TriggerServerEvent or not jsonEncode then return end
	TriggerServerEvent("sumoSaveArenaName", jsonEncode({arena = arena, name = type(name) == "string" and name or ""}))
end

SumoArenaNames = M
return M
