-- Tests for Client/scripts/Sumo/modScript.lua: joining again without a Lua reload has to replace the old version.
-- Run from the repository root with LuaJIT (what the game uses), for example with Neovim:
--   nvim -l tests/modScript_test.lua
local loaded, version, unloaded, loads = {}, 1, {}, 0
local handlers, removeErrors = {}, 0 -- BeamMP's list: event name -> {{source, func}}
extensions = {
	core_input_categories = {},
	isExtensionLoaded = function(name) return loaded[name] ~= nil end,
	unload = function(name) table.insert(unloaded, name) loaded[name] = nil end,
}
-- as in BeamMP's MPGameNetwork.lua, with its flaw: the only handler of an event is not replaced
function AddEventHandler(event, func, name)
	local source = name or debug.getinfo(2).source
	local calls = handlers[event] or {}
	handlers[event] = calls
	for index, call in ipairs(calls) do
		if call.source == source then
			local max = #calls
			calls[index] = calls[max]
			if max > 1 then calls[max] = nil end
			break
		end
	end
	table.insert(calls, {source = source, func = func})
end
function RemoveEventHandler(event, name)
	local source = name or debug.getinfo(2).source
	for index, call in ipairs(handlers[event] or {}) do
		if call.source == source then table.remove(handlers[event], index) return end
	end
	removeErrors = removeErrors + 1
end
local realLoad = loadstring
local manual = {}
function setExtensionUnloadMode(name, mode) if mode == "manual" then manual[name] = true end end
function load() end -- Lua's own, not the game's: a script that uses it to load an extension loads nothing
function extensions.load(name) -- does nothing when the extension is already there
	if loaded[name] then return end
	loads = loads + 1
	loaded[name] = version
	assert(realLoad('local v = ... AddEventHandler("event' .. name .. '", function() return v end)', "@/lua/ge/extensions/" .. name .. ".lua"))(version)
end

local function join()
	dofile("Client/scripts/Sumo/modScript.lua")
	for name in pairs(manual) do extensions.load(name) end -- what the game does after every mod script
end
local addEventHandler = AddEventHandler
join()
assert(loaded.Sumo == 1 and loaded.SumoClientReload == 1, "loaded")
assert(#unloaded == 0 and removeErrors == 0, "nothing to replace the first time")
local count = loads

version = 2
package.loaded.sumoMoverPath = "old"
join()
assert(#unloaded == count and loads == 2 * count, "every extension is replaced")
assert(unloaded[1] == "SumoClientReload" and unloaded[#unloaded] == "SumoModelCache", "those that are used by others go last")
assert(package.loaded.sumoMoverPath == nil, "the shared module is read again")
for event, calls in pairs(handlers) do
	assert(#calls == 1, event .. " has " .. #calls .. " handlers")
	assert(calls[1].func() == 2, event .. " is answered by the old version")
end
assert(AddEventHandler == addEventHandler, "BeamMP's function is back")

-- BeamMP activates every mod twice for one join
join()
for event, calls in pairs(handlers) do assert(#calls == 1, event .. " is handled " .. #calls .. " times after activating twice") end

local good = extensions.load
function extensions.load(name) if name == "SumoTests" then error("broken") end good(name) end
assert(not pcall(join), "errors are not hidden")
assert(AddEventHandler == addEventHandler, "also after an error")

-- every extension of the mod is in the list
local file = assert(io.open("Client/scripts/Sumo/modScript.lua")) local text = file:read("*a") file:close()
for _, path in ipairs(vim.fn.glob("Client/lua/ge/extensions/Sumo*.lua", true, true)) do
	local name = vim.fn.fnamemodify(path, ":t:r")
	assert(text:find("'" .. name .. "'", 1, true), name .. " is not loaded")
end
print("modScript_test: all passed")
