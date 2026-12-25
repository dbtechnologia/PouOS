--
-- pouOS — menu de démarrage en mode texte (BIOS, ou secours en UEFI).
-- Chargé automatiquement par loader.lua (try_include("local")).
--
-- En UEFI, le menu graphique rEFInd (souris et clavier) passe le choix au
-- chargeur avec « pou.direct=1 » : ce fichier démarre alors immédiatement,
-- sans afficher ce menu.
--
-- Variables transmises au système : pou.mode (live|installer|texte|normal),
-- pou.video (safe), pou.lang, pou.nettoyage. Lues par rc.d/pou_mode,
-- pou-detect et l'assistant pouOS. Le chargeur n'affiche que l'ASCII :
-- les textes sont sans accents.

local core = require("core")
local config = require("config")
local menu = require("menu")
local screen = require("screen")

local live = lfs.attributes("/etc/diskless") ~= nil

local LANGUES = { "fr", "ptbr", "pt", "es", "it", "de", "pl", "ja", "en" }
local T = {
	fr = { live = "Demarrer pouOS Live", normal = "Demarrer pouOS",
	       installer = "Installer pouOS sur ce PC", video = "Video sans echec",
	       texte = "Mode texte / diagnostic", nettoyer = "Nettoyer caches et temporaires",
	       langue = "Langue : Francais", options = "Options avancees",
	       reboot = "Redemarrer", prompt = "Invite du chargeur (Echap)",
	       auto = "Demarrage dans %d s - [Espace] pour attendre " },
	ptbr = { live = "Iniciar pouOS Live", normal = "Iniciar pouOS",
	       installer = "Instalar pouOS neste PC", video = "Video seguro",
	       texte = "Modo texto / diagnostico", nettoyer = "Limpar caches e temporarios",
	       langue = "Idioma: Portugues (Brasil)", options = "Opcoes avancadas",
	       reboot = "Reiniciar", prompt = "Prompt do carregador (Esc)",
	       auto = "Iniciando em %d s - [Espaco] para esperar " },
	pt = { live = "Iniciar pouOS Live", normal = "Iniciar pouOS",
	       installer = "Instalar pouOS neste PC", video = "Video seguro",
	       texte = "Modo de texto / diagnostico", nettoyer = "Limpar caches e temporarios",
	       langue = "Idioma: Portugues (Portugal)", options = "Opcoes avancadas",
	       reboot = "Reiniciar", prompt = "Linha de comandos (Esc)",
	       auto = "A iniciar em %d s - [Espaco] para aguardar " },
	es = { live = "Iniciar pouOS Live", normal = "Iniciar pouOS",
	       installer = "Instalar pouOS en este PC", video = "Video seguro",
	       texte = "Modo texto / diagnostico", nettoyer = "Limpiar caches y temporales",
	       langue = "Idioma: Espanol", options = "Opciones avanzadas",
	       reboot = "Reiniciar", prompt = "Consola del cargador (Esc)",
	       auto = "Iniciando en %d s - [Espacio] para esperar " },
	it = { live = "Avvia pouOS Live", normal = "Avvia pouOS",
	       installer = "Installa pouOS su questo PC", video = "Video sicuro",
	       texte = "Modalita testo / diagnostica", nettoyer = "Pulisci cache e temporanei",
	       langue = "Lingua: Italiano", options = "Opzioni avanzate",
	       reboot = "Riavvia", prompt = "Prompt del loader (Esc)",
	       auto = "Avvio tra %d s - [Spazio] per attendere " },
	de = { live = "pouOS Live starten", normal = "pouOS starten",
	       installer = "pouOS auf diesem PC installieren", video = "Sicherer Videomodus",
	       texte = "Textmodus / Diagnose", nettoyer = "Caches und Temporaeres leeren",
	       langue = "Sprache: Deutsch", options = "Erweiterte Optionen",
	       reboot = "Neustart", prompt = "Loader-Eingabe (Esc)",
	       auto = "Start in %d s - [Leertaste] zum Warten " },
	pl = { live = "Uruchom pouOS Live", normal = "Uruchom pouOS",
	       installer = "Zainstaluj pouOS na tym PC", video = "Bezpieczny tryb wideo",
	       texte = "Tryb tekstowy / diagnostyka", nettoyer = "Wyczysc pamiec podreczna",
	       langue = "Jezyk: Polski", options = "Opcje zaawansowane",
	       reboot = "Uruchom ponownie", prompt = "Wiersz polecen (Esc)",
	       auto = "Start za %d s - [Spacja] aby czekac " },
	ja = { live = "pouOS Live o kidou", normal = "pouOS o kidou",
	       installer = "pouOS o kono PC ni insutoru", video = "Anzen bideo modo",
	       texte = "Tekisuto modo / shindan", nettoyer = "Kyasshu o sakujo",
	       langue = "Gengo: Nihongo", options = "Kodo na opushon",
	       reboot = "Saikidou", prompt = "Roodaa puromputo (Esc)",
	       auto = "%d byou de kidou - [Supesu] de teishi " },
	en = { live = "Start pouOS Live", normal = "Start pouOS",
	       installer = "Install pouOS on this PC", video = "Safe video mode",
	       texte = "Text mode / diagnostics", nettoyer = "Clear caches and temp files",
	       langue = "Language: English", options = "Advanced options",
	       reboot = "Reboot", prompt = "Loader prompt (Esc)",
	       auto = "Booting in %d s - [Space] to pause " },
}

-- ISO universelle : l'édition 32 bits (Légère, i386) est embarquée sur le même support, dans une partition GPT
-- (étiquette pouOS_Legere, repérée par le fichier /boot/pou-legere). Un processeur sans mode 64 bits ne peut pas démarrer
-- le noyau amd64 : le chargeur le refuse (« CPU doesn't support long mode ») et rend la main ; on démarre alors
-- l'édition 32 bits d'office. Entrées manuelles aussi au menu. (UEFI : édition 64 bits seulement.)
local T32 = {
	fr = { l32 = "Demarrer pouOS 32 bits (Legere)", i32 = "Installer pouOS 32 bits (Legere)",
	       msg = "Processeur sans mode 64 bits : edition 32 bits (Legere)" },
	ptbr = { l32 = "Iniciar pouOS 32 bits (Leve)", i32 = "Instalar pouOS 32 bits (Leve)",
	       msg = "Processador sem modo 64 bits: edicao 32 bits (Leve)" },
	pt = { l32 = "Iniciar pouOS 32 bits (Leve)", i32 = "Instalar pouOS 32 bits (Leve)",
	       msg = "Processador sem modo de 64 bits: edicao 32 bits (Leve)" },
	es = { l32 = "Iniciar pouOS 32 bits (Ligera)", i32 = "Instalar pouOS 32 bits (Ligera)",
	       msg = "Procesador sin modo de 64 bits: edicion 32 bits (Ligera)" },
	it = { l32 = "Avvia pouOS 32 bit (Leggera)", i32 = "Installa pouOS 32 bit (Leggera)",
	       msg = "Processore senza modalita a 64 bit: edizione a 32 bit (Leggera)" },
	de = { l32 = "pouOS 32 Bit starten (Leicht)", i32 = "pouOS 32 Bit installieren (Leicht)",
	       msg = "Prozessor ohne 64-Bit-Modus: 32-Bit-Edition (Leicht)" },
	pl = { l32 = "Uruchom pouOS 32 bity (Lekki)", i32 = "Zainstaluj pouOS 32 bity (Lekki)",
	       msg = "Procesor bez trybu 64-bitowego: wydanie 32-bitowe (Lekkie)" },
	ja = { l32 = "pouOS 32 bitto (Karui) o kidou", i32 = "pouOS 32 bitto (Karui) o insutoru",
	       msg = "64 bitto modo nashi: 32 bitto-ban (Karui)" },
	en = { l32 = "Start pouOS 32-bit (Light)", i32 = "Install pouOS 32-bit (Light)",
	       msg = "CPU without 64-bit mode: starting the 32-bit (Light) edition" },
}

-- Langue choisie dans le menu graphique (prioritaire sur loader.conf)
if loader.getenv("pou.lang.efi") ~= nil then
	loader.setenv("pou.lang", loader.getenv("pou.lang.efi"))
end

local idx = 1
do
	local deja = loader.getenv("pou.lang")
	for i, l in ipairs(LANGUES) do
		if l == deja then idx = i end
	end
end
local function t(cle) return T[LANGUES[idx]][cle] end
local function t32(cle) return (T32[LANGUES[idx]] or T32.en)[cle] end

-- Édition 32 bits embarquée : le chargeur ne voit que le système de fichiers ISO9660 du disque entier (il ignore les
-- partitions GPT d'une ISO hybride). L'image prépare donc /boot/lua/kernel386, un enregistrement ISO9660 qui désigne
-- directement le noyau i386 stocké dans la partition 32 bits. Le chargeur peut lire ce fichier, pas ses modules : le système
-- 32 bits les charge lui-même au démarrage (rc.d/pou_kld32). Absent d'un système installé, d'un CD gravé ou d'un démarrage UEFI.
local KERNEL32 = "/boot/lua/kernel386"
local ok32_cache
local function ok32()
	if ok32_cache ~= nil then return ok32_cache end
	ok32_cache = false
	if core.isUEFIBoot() or not live then return false end   -- seulement le Live : jamais sur un système installé
	local ok, a = pcall(lfs.attributes, KERNEL32)
	if ok and a ~= nil and (a.size or 0) > 1000000 then ok32_cache = true end
	return ok32_cache
end

-- [Entrée] dans le menu standard : valeurs par défaut cohérentes
if loader.getenv("pou.mode") == nil then
	loader.setenv("pou.mode", live and "live" or "normal")
end
loader.setenv("pou.lang", LANGUES[idx])

-- Écran de démarrage pouOS : le chargeur ne peut pas afficher d'image en
-- mode console EFI, donc écran noir et texte noir sur noir (aucun logo ni
-- message). L'animation pouOS prend le relais avec le splash KDE.
local function ecran_pou()
	if loader.getenv("boot_mute") == "NO" or loader.getenv("boot_verbose") == "YES" then return end
	pcall(function()
		io.write("\027[30;40m\027[?25l")
		screen.clear()
	end)
end

-- Variables transmises au système et réglages d'affichage du démarrage
local function appliquer(mode, video)
	loader.setenv("pou.mode", mode)
	if video then loader.setenv("pou.video", video) end
	-- Messages du noyau visibles uniquement pour le diagnostic
	if mode == "texte" or video == "safe" then
		loader.setenv("boot_mute", "NO")
	end
	loader.setenv("pou.lang", LANGUES[idx])
	if mode == "texte" or video == "safe" then
		loader.setenv("module_verbose", "1")
		loader.setenv("boot_verbose", "YES")
	else
		ecran_pou()
	end
end

-- Édition 32 bits : décharge le noyau 64 bits et charge le noyau i386 de la partition embarquée
local function demarrer32(mode, video)
	if not ok32() then return end
	pcall(function() io.write("\027[0m\027[?25h") end)
	print(t32("msg"))
	loader.perform("unload")
	loader.setenv("vfs.root.mountfrom", "cd9660:/dev/iso9660/pouOS_Legere")
	loader.setenv("vfs.root.mountfrom.options", "ro")
	loader.setenv("pou.universel32", "1")
	appliquer(mode, video)
	core.setSingleUser(false)
	loader.perform("load " .. KERNEL32)
	loader.perform("boot")
end

local function demarrer(mode, video)
	appliquer(mode, video)
	core.setSingleUser(false)
	core.boot()
	-- Le démarrage 64 bits a échoué (processeur sans mode 64 bits, par ex.) : édition 32 bits si elle est présente
	if ok32() then demarrer32(mode, video) end
end

-- Démarrage direct demandé par le menu graphique rEFInd
if loader.getenv("pou.direct") == "1" then
	local mode = loader.getenv("pou.mode") or (live and "live" or "normal")
	demarrer(mode, loader.getenv("pou.video"))
end

local function entree(cle, action, tt)
	return { entry_type = core.MENU_ENTRY, name = function() return (tt or t)(cle) end, func = action }
end

local E = {
	normal    = entree(live and "live" or "normal", function() demarrer(live and "live" or "normal") end),
	installer = entree("installer", function() demarrer("installer") end),
	video     = entree("video", function() demarrer(live and "live" or "normal", "safe") end),
	texte     = entree("texte", function() demarrer("texte") end),
	nettoyer  = entree("nettoyer", function()
		loader.setenv("pou.nettoyage", "1")
		demarrer(live and "live" or "normal")
	end),
	langue    = entree("langue", function()
		idx = idx % #LANGUES + 1
		loader.setenv("pou.lang", LANGUES[idx])
	end),
	reboot    = entree("reboot", function() loader.perform("reboot") end),
	l32       = entree("l32", function() demarrer32(live and "live" or "normal") end, t32),
	i32       = entree("i32", function() demarrer32("installer") end, t32),
}

menu.welcome.entries = function()
	local std = menu.welcome.all_entries
	local options = {}
	for k, v in pairs(std.boot_options) do options[k] = v end
	options.name = function() return t("options") end
	local prompt = {}
	for k, v in pairs(std.prompt) do prompt[k] = v end
	prompt.name = function() return t("prompt") end

	local liste = { E.normal }
	if live then liste[#liste + 1] = E.installer end
	if ok32() then
		liste[#liste + 1] = E.l32
		if live then liste[#liste + 1] = E.i32 end
	end
	liste[#liste + 1] = E.video
	liste[#liste + 1] = E.texte
	liste[#liste + 1] = E.nettoyer
	liste[#liste + 1] = E.langue
	liste[#liste + 1] = { entry_type = core.MENU_SEPARATOR }
	liste[#liste + 1] = options
	liste[#liste + 1] = E.reboot
	liste[#liste + 1] = prompt
	return liste
end

-- Compte à rebours traduit (copie de menu.autoboot de FreeBSD)
function menu.autoboot(delay)
	local x = loader.getenv("loader_menu_timeout_x") or 4
	local y = loader.getenv("loader_menu_timeout_y") or 24
	local endtime = loader.time() + delay
	local last
	repeat
		local time = endtime - loader.time()
		if last == nil or last ~= time then
			last = time
			screen.setcursor(x, y)
			printc(string.format(t("auto"), time))
			screen.defcursor()
		end
		if io.ischar() then
			local ch = io.getchar()
			if ch == core.KEY_ENTER then
				break
			else
				screen.setcursor(1, y)
				printc(string.rep(" ", 79))
				screen.defcursor()
				return ch
			end
		end
		loader.delay(50000)
	until time <= 0
	demarrer(live and "live" or "normal")
	return nil
end
