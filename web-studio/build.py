from pathlib import Path
p=Path(__file__).parent
core=(p/'rig-core.mjs').read_text().replace('export ','')
art='\n'.join((p/'rig-art.mjs').read_text().splitlines()[1:]).replace('export ','')
(p/'rig-lab.html').write_text((p/'rig-lab.template.html').read_text().replace('/* CORE */',core).replace('/* ART */',art))
