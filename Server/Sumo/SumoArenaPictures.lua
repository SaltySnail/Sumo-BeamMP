-- Pictures of the arenas for the arena vote, stored as Data/arenas/<arena>/picture.jpg,
-- and of the class cars for the vehicle selection, stored next to their config: vehicles/bx/Holiday.pc -> Holiday.jpg.
-- An admin's game takes them (see SumoPictures.lua of the client), players download the ones they don't have yet.
-- Pure Lua (no BeamMP APIs) so it can be tested standalone, see tests/arenaPictures_test.lua.
-- BeamMP loads every top-level .lua file of the plugin into one state, so Sumo.lua uses the global below.

SumoArenaPictures = {}

SumoArenaPictures.MAX_BYTES = 400 * 1024

local B64 = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
local b64Values = {}
for i = 1, #B64 do b64Values[B64:byte(i)] = i - 1 end

local cache = {} -- file -> {version = string, base64 = string once someone needs it}, or false when there is no picture

function SumoArenaPictures.encodeBase64(bytes)
	local out = {}
	for i = 1, #bytes, 3 do
		local a, b, c = bytes:byte(i, i + 2)
		local n = a * 65536 + (b or 0) * 256 + (c or 0)
		local i1, i2 = math.floor(n / 262144) + 1, math.floor(n / 4096) % 64 + 1
		local i3, i4 = math.floor(n / 64) % 64 + 1, n % 64 + 1
		out[#out + 1] = B64:sub(i1, i1) .. B64:sub(i2, i2) .. (b and B64:sub(i3, i3) or "=") .. (c and B64:sub(i4, i4) or "=")
	end
	return table.concat(out)
end

function SumoArenaPictures.decodeBase64(text) -- nil when it is not valid base64
	if type(text) ~= "string" or #text == 0 or #text % 4 ~= 0 then return nil end
	local body, padding = text:match("^([%w+/]*)(=*)$")
	if not body or #padding > 2 then return nil end
	local out = {}
	for i = 1, #body, 4 do
		local a, b, c, d = body:byte(i, i + 3)
		local n = b64Values[a] * 262144 + b64Values[b] * 4096 + (c and b64Values[c] or 0) * 64 + (d and b64Values[d] or 0)
		local bytes = string.char(math.floor(n / 65536), math.floor(n / 256) % 256, n % 256)
		out[#out + 1] = bytes:sub(1, d and 3 or c and 2 or 1)
	end
	return table.concat(out)
end

-- changes whenever the picture changes, so players know when to download it again
function SumoArenaPictures.version(bytes)
	local a, b = 1, 0
	for i = 1, #bytes do
		a = (a + bytes:byte(i)) % 65521
		b = (b + a) % 65521
	end
	return string.format("%x%04x%04x", #bytes, b, a)
end

local function picturePath(dataPath, arenaName)
	return dataPath .. "arenas/" .. arenaName .. "/picture.jpg"
end

local function carPicturePath(dataPath, configPath)
	return dataPath .. configPath:gsub("%.pc$", "") .. ".jpg"
end

local function readBytes(path)
	local file = io.open(path, "rb")
	if not file then return nil end
	local bytes = file:read("*a")
	file:close()
	return bytes
end

local function isUsablePicture(bytes) -- a JPG, or a PNG that someone named .jpg (the UI shows those too)
	return bytes ~= nil and (bytes:sub(1, 3) == "\255\216\255" or bytes:sub(1, 4) == "\137PNG") and #bytes <= SumoArenaPictures.MAX_BYTES
end

local function getVersion(path) -- nil without a usable picture
	if cache[path] == nil then
		cache[path] = false
		local bytes = readBytes(path)
		if isUsablePicture(bytes) then
			cache[path] = {version = SumoArenaPictures.version(bytes)}
		elseif bytes then
			print(path .. " is not a JPG of at most " .. SumoArenaPictures.MAX_BYTES / 1024 .. " KB, ignoring it")
		end
	end
	return cache[path] and cache[path].version or nil
end

local function getPicture(path) -- {version, base64}, or nil without a picture
	if not getVersion(path) then return nil end
	if not cache[path].base64 then
		local bytes = readBytes(path) -- can be another picture by now, so its version is taken again
		if not isUsablePicture(bytes) then
			cache[path] = false
			return nil
		end
		cache[path] = {version = SumoArenaPictures.version(bytes), base64 = SumoArenaPictures.encodeBase64(bytes)}
	end
	return cache[path]
end

local function savePicture(path, base64) -- true, or false and what went wrong
	if type(base64) ~= "string" or #base64 > SumoArenaPictures.MAX_BYTES * 4 / 3 + 4 then return false, "the picture is too big" end
	local bytes = SumoArenaPictures.decodeBase64((base64:gsub("-", "Z"))) -- see encodeForUpload in the client's SumoPictures.lua
	if not isUsablePicture(bytes) then return false, "it is not a valid JPG" end
	local file = io.open(path, "wb")
	if not file then return false, "couldn't write " .. path end
	file:write(bytes)
	file:close()
	cache[path] = {version = SumoArenaPictures.version(bytes)}
	return true
end

function SumoArenaPictures.get(dataPath, arenaName)
	return getPicture(picturePath(dataPath, arenaName))
end

function SumoArenaPictures.versions(dataPath, arenaNames) -- arena name -> version, of the arenas that have a picture
	local versions = {}
	for _, name in pairs(arenaNames) do
		versions[name] = getVersion(picturePath(dataPath, name))
	end
	return versions
end

function SumoArenaPictures.save(dataPath, arenaName, base64)
	return savePicture(picturePath(dataPath, arenaName), base64)
end

function SumoArenaPictures.getCar(dataPath, configPath)
	return getPicture(carPicturePath(dataPath, configPath))
end

function SumoArenaPictures.carVersions(dataPath, classes) -- config path -> version, or "" for a car without a picture
	local versions = {}
	for _, cars in pairs(classes) do
		for _, configPath in ipairs(cars) do
			versions[configPath] = versions[configPath] or getVersion(carPicturePath(dataPath, configPath)) or ""
		end
	end
	return versions
end

function SumoArenaPictures.saveCar(dataPath, configPath, base64)
	local path = carPicturePath(dataPath, configPath)
	local original = readBytes(path)
	local saved, reason = savePicture(path, base64)
	-- the first picture is kept, it may be hand made
	if saved and original and not readBytes(path .. ".bak") then
		local backup = io.open(path .. ".bak", "wb")
		if backup then
			backup:write(original)
			backup:close()
		end
	end
	return saved, reason
end

function SumoArenaPictures.forget() -- read the files again, someone may have replaced them by hand
	cache = {}
end
