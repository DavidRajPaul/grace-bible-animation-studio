from pathlib import Path
p=Path(__file__).parent; template=(p/'creator.template.html').read_text();imports="import {ARCHETYPES} from './rig-core.mjs';\nimport {CreatorRenderer,loadCreatorPack,defaultCharacter,validateCharacter,cast,colorsDefault} from './creator-art.mjs';"
(p/'creator.html').write_text(template.replace('/* IMPORTS */',imports))
pack=p/'assets/creator-private/creator-pack.json'
if pack.exists():
 core=(p/'rig-core.mjs').read_text().replace('export ','');art='\n'.join((p/'creator-art.mjs').read_text().splitlines()[2:]).replace('export ','')
 ari=(p/'rig-art.mjs').read_text().split('// BEGIN ARTICULATED ARI')[1].split('// END ARTICULATED ARI')[0]
 # The marker line contains prose following a dash: discard it.
 ari=ari[ari.index('\n')+1:]
 (p/'creator-offline.html').write_text(template.replace('/* IMPORTS */',core+'\n'+ari+'\n'+art).replace('/* PACK */null',pack.read_text()))
