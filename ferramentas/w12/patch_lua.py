import sys
p = sys.argv[1]; s = open(p).read()
def rep(a, b):
    global s
    assert s.count(a) == 1, a[:60]
    s = s.replace(a, b)

# 1) textes : support d'installation (menu du système installé)
rep('''local function tinst() return TINST[LANGUES[idx]] or TINST.en end''',
'''local function tinst() return TINST[LANGUES[idx]] or TINST.en end
local TMEDIA = {fr = "Demarrer le support d'installation pouOS", ptbr = "Iniciar a midia de instalacao do pouOS",
                pt = "Iniciar o suporte de instalacao do pouOS", es = "Iniciar el medio de instalacion de pouOS",
                it = "Avvia il supporto di installazione pouOS", de = "pouOS-Installationsmedium starten",
                pl = "Uruchom nosnik instalacyjny pouOS", ja = "pouOS insutoru media o kidou",
                en = "Start the pouOS installation media"}
local function tmedia() return TMEDIA[LANGUES[idx]] or TMEDIA.en end''')

# 2) démarrage du système installé : chemin direct (chargeur) puis, à défaut, noyau du support + bascule (rc.d/pou_installe)
old_start = s.index("local function demarrer_installe()")
old_end = s.index("-- Démarrage direct demandé par le menu graphique rEFInd")
s = s[:old_start] + '''-- Architecture notée dans la marque (« pouOS AAAA-MM-JJ amd64|i386 »)
local function arch_installe(dev)
	local ok, f = pcall(io.open, dev .. "/etc/pou-installe")
	if not ok or f == nil then return nil end
	local txt = io.read(f) or ""
	io.close(f)
	if txt:find("i386") then return "i386" end
	if txt:find("amd64") then return "amd64" end
	return nil
end

-- Chemin universel : le noyau du support (identique à celui du système installé) démarre, rc.d/pou_installe cherche
-- le système installé sur tous les disques que le NOYAU voit (lecteur de cartes SD interne, contrôleurs que le BIOS/UEFI
-- n'expose pas…) et bascule dessus (reboot -r). Rien trouvé : le Live continue.
local function demarrer_installe_noyau(edition)
	pcall(function() io.write("\\027[0m\\027[?25h") end)
	loader.setenv("kern.geom.label.disk_ident.enable", "0")   -- étiquettes /dev/gpt/pou-* comme sur le système installé
	if edition == "i386" then
		demarrer32("installe")
	else
		demarrer("installe")
	end
	return false
end

local function demarrer_installe()
	local dev = trouver_installe()
	if dev == nil then return demarrer_installe_noyau() end
	local arch = arch_installe(dev)
	if arch == "i386" then return demarrer_installe_noyau("i386") end
	pcall(function() io.write("\\027[0m\\027[?25h") end)
	local orig_cur, orig_load = loader.getenv("currdev"), loader.getenv("loaddev")
	loader.perform("unload")
	for _, v in ipairs({ "pou.direct", "pou.universel32", "pou.video", "pou.nettoyage", "vfs.root.mountfrom",
	                     "vfs.root.mountfrom.options" }) do loader.unsetenv(v) end
	loader.setenv("currdev", dev)
	loader.setenv("loaddev", dev)
	config.reload()                       -- loader.conf et modules du système installé
	loader.setenv("pou.mode", "normal")
	loader.setenv("pou.lang", LANGUES[idx])
	if dev:sub(1, 4) == "zfs:" then loader.setenv("vfs.root.mountfrom", "zfs:pouOS/ROOT/default") end
	ecran_pou()
	core.setSingleUser(false)
	core.boot()
	-- Le chargeur n'a pas pu démarrer le noyau du disque : on revient au support et on passe par le noyau du support
	loader.perform("unload")
	if orig_cur then loader.setenv("currdev", orig_cur) end
	if orig_load then loader.setenv("loaddev", orig_load) end
	config.reload()
	loader.setenv("pou.lang", LANGUES[idx])
	return demarrer_installe_noyau()
end

-- Système installé : support d'installation pouOS branché (clé USB, carte, DVD) que le chargeur voit
local media_cache
local function trouver_media()
	if media_cache ~= nil then return media_cache or nil end
	media_cache = false
	if live then return nil end
	local cur = loader.getenv("currdev") or ""
	local base = cur:match("^(disk%d+)") or cur
	local cands = { "cd0:", "cd1:" }
	for d = 0, 7 do cands[#cands + 1] = string.format("disk%d:", d) end
	for _, dev in ipairs(cands) do
		if dev:sub(1, #dev - 1) ~= base then
			local ok, a = pcall(lfs.attributes, dev .. "/usr/local/etc/pou/build-id")
			local ok2, b = pcall(lfs.attributes, dev .. "/etc/diskless")
			if ok and a ~= nil and ok2 and b ~= nil then media_cache = dev; return dev end
		end
	end
	return nil
end

local function demarrer_media()
	local dev = trouver_media()
	if dev == nil then return false end
	pcall(function() io.write("\\027[0m\\027[?25h") end)
	-- BIOS, clé ou carte : on enchaîne sur le secteur de démarrage du support -> son propre menu (Live, installateur, 32 bits)
	if dev:sub(1, 4) == "disk" and loader.getenv("efi-version") == nil then
		pcall(loader.perform, "chain " .. dev)
	end
	-- Sinon (DVD, UEFI) : noyau et réglages du support, racine Live
	loader.perform("unload")
	for _, v in ipairs({ "pou.direct", "pou.universel32", "pou.video", "pou.nettoyage", "vfs.root.mountfrom",
	                     "vfs.root.mountfrom.options" }) do loader.unsetenv(v) end
	loader.setenv("currdev", dev)
	loader.setenv("loaddev", dev)
	config.reload()
	loader.setenv("pou.mode", "live")
	loader.setenv("pou.lang", LANGUES[idx])
	ecran_pou()
	core.setSingleUser(false)
	core.boot()
	return false
end

''' + s[old_end:]

# 3) rEFInd « pou.direct » : système installé ou support d'installation
rep('''	if mode == "installe" then
		demarrer_installe()               -- aucun pouOS installé trouvé : menu ci-dessous
		loader.setenv("pou.mode", live and "live" or "normal")
	else''', '''	if mode == "installe" then
		demarrer_installe()               -- échec complet du démarrage : menu ci-dessous
		loader.setenv("pou.mode", live and "live" or "normal")
	elseif mode == "media" then
		demarrer_media()
		loader.setenv("pou.mode", live and "live" or "normal")
	else''')

# 4) entrées du menu
rep('''	inst      = { entry_type = core.MENU_ENTRY, name = function() return tinst() end, func = function() demarrer_installe() end },''',
'''	inst      = { entry_type = core.MENU_ENTRY, name = function() return tinst() end, func = function() demarrer_installe() end },
	media     = { entry_type = core.MENU_ENTRY, name = function() return tmedia() end, func = function() demarrer_media() end },''')
rep('''	if trouver_installe() then liste[#liste + 1] = E.inst end''',
'''	-- Support Live : entrée toujours présente (le noyau trouve aussi les disques que le chargeur ne voit pas)
	if live then liste[#liste + 1] = E.inst end
	if trouver_media() then liste[#liste + 1] = E.media end''')
open(p, "w").write(s)
print("ok", p)
