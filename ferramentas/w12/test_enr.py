import importlib.machinery, time, sys, os, subprocess
m = importlib.machinery.SourceFileLoader("enr", "/tmp/f/pou-enregistreur").load_module()
srcs = m.sources_son(); print("sources", srcs)
sons = [n for n, d in srcs][:2]
e = m.Enregistrement((0, 0, 1280, 720), sons, True)
e.demarrer(); time.sleep(int(sys.argv[1]) if len(sys.argv) > 1 else 8)
ok = e.arreter(); print("ok", ok, e.fichier, os.path.getsize(e.fichier) if os.path.exists(e.fichier) else -1)
print(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_name,codec_type,width,height,sample_rate,duration", "-of", "compact", e.fichier], capture_output=True, text=True).stdout)
