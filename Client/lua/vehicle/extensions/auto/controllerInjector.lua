
local M = {}

local includedControllerTypes = {
	-- PAafterburner --
	["ab3"] = {
		["abInputDown"] = {},
		["abInputUp"] = {},
	}
}

local function loadFunctions()
	if controllerSyncVE ~= nil then
		controllerSyncVE.addControllerTypes(includedControllerTypes)
	else
		dump("controllerSyncVE not found")
	end
end

M.onBeamMPLoadControllerSyncFunctions = loadFunctions

return M
