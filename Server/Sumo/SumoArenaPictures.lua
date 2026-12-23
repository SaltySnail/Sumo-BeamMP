-- Pictures of the arenas for the arena vote, stored as Data/arenas/<arena>/picture.jpg.
-- An admin's game takes them (see SumoPictures.lua of the client), players download the ones they don't have yet.
-- Pure Lua (no BeamMP APIs) so it can be tested standalone, see tests/arenaPictures_test.lua.
-- BeamMP loads every top-level .lua file of the plugin into one state, so Sumo.lua uses the global below.

SumoArenaPictures = {}

SumoArenaPictures.MAX_BYTES = 400 * 1024

local B64 = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
local b64Values = {}
for i = 1, #B64 do b64Values[B64:byte(i)] = i - 1 end

local cache = {} -- arena name -> {version = string, base64 = string}, or false when the arena has no picture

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

local function remember(arenaName, bytes)
	cache[arenaName] = {version = SumoArenaPictures.version(bytes), base64 = SumoArenaPictures.encodeBase64(bytes)}
	return cache[arenaName]
end

local function isUsablePicture(bytes)
	return bytes ~= nil and bytes:sub(1, 3) == "\255\216\255" and #bytes <= SumoArenaPictures.MAX_BYTES
end

function SumoArenaPictures.get(dataPath, arenaName) -- {version, base64}, or nil without a picture
	if cache[arenaName] == nil then
		cache[arenaName] = false
		local file = io.open(picturePath(dataPath, arenaName), "rb")
		if file then
			local bytes = file:read("*a")
			file:close()
			if isUsablePicture(bytes) then
				remember(arenaName, bytes)
			else
				print("The picture of arena " .. arenaName .. " is not a JPG of at most " .. SumoArenaPictures.MAX_BYTES / 1024 .. " KB, ignoring it")
			end
		end
	end
	return cache[arenaName] or nil
end

function SumoArenaPictures.versions(dataPath, arenaNames) -- arena name -> version, of the arenas that have a picture
	local versions = {}
	for _, name in pairs(arenaNames) do
		local picture = SumoArenaPictures.get(dataPath, name)
		if picture then versions[name] = picture.version end
	end
	return versions
end

function SumoArenaPictures.save(dataPath, arenaName, base64) -- true, or false and what went wrong
	if type(base64) ~= "string" or #base64 > SumoArenaPictures.MAX_BYTES * 4 / 3 + 4 then return false, "the picture is too big" end
	local bytes = SumoArenaPictures.decodeBase64((base64:gsub("-", "Z"))) -- see encodeForUpload in the client's SumoPictures.lua
	if not isUsablePicture(bytes) then return false, "it is not a valid JPG" end
	local file = io.open(picturePath(dataPath, arenaName), "wb")
	if not file then return false, "couldn't write " .. picturePath(dataPath, arenaName) end
	file:write(bytes)
	file:close()
	remember(arenaName, bytes)
	return true
end

function SumoArenaPictures.forget() -- read the files again, someone may have replaced them by hand
	cache = {}
end
