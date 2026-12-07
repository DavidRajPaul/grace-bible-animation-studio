import ctypes as c, numpy as np,json
from scipy.io import wavfile
from pathlib import Path
R=Path(__file__).resolve().parents[1]; A=R/'assets/audio'
l=c.CDLL('libespeak.so.1')
class Id(c.Union): _fields_=[('number',c.c_int),('name',c.c_char_p),('string',c.c_char*8)]
class Event(c.Structure): _fields_=[('type',c.c_int),('unique_identifier',c.c_uint),('text_position',c.c_int),('length',c.c_int),('audio_position',c.c_int),('sample',c.c_int),('user_data',c.c_void_p),('id',Id)]
CB=c.CFUNCTYPE(c.c_int,c.POINTER(c.c_short),c.c_int,c.POINTER(Event)); rate=l.espeak_Initialize(2,0,None,1);a=[];events=[]
@CB
def cb(w,n,e):
 if w and n:a.append(np.ctypeslib.as_array(w,shape=(n,)).copy())
 i=0
 while e[i].type:
  if e[i].type==7:events.append((e[i].audio_position,e[i].id.string.decode(errors='ignore')))
  i+=1
 return 0
l.espeak_SetSynthCallback(cb)
lines=[('hook','narrator','Iron sinks in water. But the Bible records a remarkable miracle.'),('accident','narrator','One day, near the Jordan River, a man was cutting wood when his borrowed axe head fell into the water.'),('alas','woodcutter','Alas, master! for it was borrowed.'),('where','elisha','Where fell it?'),('stick','narrator','The man showed him the place. Elisha cut a stick and threw it into the water.'),('miracle','narrator','Then something extraordinary happened. The iron floated!'),('take','elisha','Take it up to thee.'),('recover','narrator','The man reached out and recovered it.'),('ending','narrator','Read this remarkable event in Second Kings, chapter six, verses one through seven.')]
voices={'narrator':('en-us+f3',150,46),'woodcutter':('en-us+m2',143,49),'elisha':('en-uk+m3',135,37)}
def vis(p):
 if p.startswith('_'):return 'X'
 if p in ('m','b','p'):return 'A'
 if p in ('f','v'):return 'G'
 if p in ('l','t','d','n','s','z','S','Z','T','D','k','g','r','h','N','tS','dZ'):return 'B'
 if p.startswith(('u','w','oU','U')):return 'F'
 if p.startswith(('O','o')):return 'E'
 if p.startswith(('a','A','V')):return 'D'
 if p.startswith(('I','i','e','E')):return 'H'
 return 'C'
result=[]
for id,who,txt in lines:
 a.clear();events.clear();voice,speed,pitch=voices[who];l.espeak_SetVoiceByName(voice.encode());l.espeak_SetParameter(1,speed,0);l.espeak_SetParameter(3,pitch,0);l.espeak_SetParameter(4,35,0);b=txt.encode();l.espeak_Synth(b,len(b)+1,0,1,0,1,None,None);l.espeak_Synchronize();audio=np.concatenate(a);wavfile.write(A/f'{id}.wav',rate,audio)
 cues=[{'start':round(ms/1000,3),'end':round((events[i+1][0]/1000 if i+1<len(events) else len(audio)/rate),3),'value':vis(p),'phoneme':p} for i,(ms,p) in enumerate(events) if i+1==len(events) or events[i+1][0]>ms];(A/f'{id}.json').write_text(json.dumps({'metadata':{'engine':'eSpeak synthesis phoneme events, not independently forced-aligned','duration':len(audio)/rate},'mouthCues':cues},indent=2));result.append({'id':id,'speaker':who,'text':txt,'duration':len(audio)/rate,'voice':voice})
(R/'episodes/lines.json').write_text(json.dumps(result,indent=2));print([(x['id'],round(x['duration'],2)) for x in result])
