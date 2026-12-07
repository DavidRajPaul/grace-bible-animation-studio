import hashlib, json, sys, tempfile, unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'rendering'))
from scene import validate_scene, validate_cues, mouth_at, retime, local_path

class SceneTests(unittest.TestCase):
    def setUp(self):
        self.scene=json.loads((ROOT/'episodes/acceptance_v2.json').read_text())
        self.lines={x['id']:x for x in json.loads((ROOT/'episodes/lines.json').read_text())}
    def test_valid_scene(self):validate_scene(self.scene,self.lines)
    def test_gap(self):
        self.scene['shots'][1]['start']+=.1
        with self.assertRaises(ValueError):validate_scene(self.scene,self.lines)
    def test_camera_outside(self):
        self.scene['shots'][0]['camera'][0]=1000
        with self.assertRaises(ValueError):validate_scene(self.scene,self.lines)
    def test_wrong_speaker(self):
        self.scene['dialogue'][0]['actor']='elisha'
        with self.assertRaises(ValueError):validate_scene(self.scene,self.lines)
    def test_duplicate_key_time(self):
        self.scene['acting']['elisha']['head'][1][0]=0
        with self.assertRaises(ValueError):validate_scene(self.scene,self.lines)
    def test_bad_cues(self):
        for cues in [[{'start':0,'end':.5,'value':'Q'}],[{'start':0,'end':.7,'value':'A'},{'start':.5,'end':1,'value':'B'}],[{'start':0,'end':2,'value':'X'}]]:
            with self.subTest(cues=cues),self.assertRaises(ValueError):validate_cues({'mouthCues':cues},1)
    def test_audio_hash_and_transcript(self):
        with tempfile.TemporaryDirectory() as d:
            wav=Path(d)/'test.wav';wav.write_bytes(b'fixture')
            data={'metadata':{'engine':'rhubarb','voice_engine':'kokoro','transcript':'hello','audio_sha256':hashlib.sha256(wav.read_bytes()).hexdigest()},'mouthCues':[{'start':0,'end':1,'value':'A'}]}
            validate_cues(data,1,release=True,wav=wav,transcript='hello')
            with self.assertRaises(ValueError):validate_cues(data,1,release=True,wav=wav,transcript='changed')
            wav.write_bytes(b'changed')
            with self.assertRaises(ValueError):validate_cues(data,1,release=True,wav=wav,transcript='hello')
    def test_cue_gap_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            wav=Path(d)/'test.wav';wav.write_bytes(b'fixture')
            data={'metadata':{'engine':'rhubarb','voice_engine':'kokoro','transcript':'hello','audio_sha256':hashlib.sha256(wav.read_bytes()).hexdigest()},'mouthCues':[{'start':0,'end':.4,'value':'A'},{'start':.6,'end':1,'value':'X'}]}
            with self.assertRaises(ValueError):validate_cues(data,1,release=True,wav=wav,transcript='hello')
    def test_only_speaker_moves_mouth(self):
        tracks=[{'actor':'elisha','start':1,'duration':1,'cues':[{'start':0,'end':1,'value':'D'}]}]
        self.assertEqual(mouth_at(tracks,'elisha',1.5),'D');self.assertEqual(mouth_at(tracks,'woodcutter',1.5),'X');self.assertEqual(mouth_at(tracks,'elisha',2),'X')
    def test_retime_multiple_lines(self):
        original={'alas':3.4,'where':1.3};new={'alas':4.4,'where':.8};s=retime(self.scene,original,new)
        self.assertAlmostEqual(s['duration'],12);self.assertAlmostEqual(s['dialogue'][1]['start'],6.35);self.assertEqual(s['actors'],self.scene['actors']);validate_scene(s,self.lines)
        self.assertEqual(self.scene['duration'],11.5)
    def test_retime_single_or_zero_lines(self):
        self.scene['dialogue']=self.scene['dialogue'][:1];s=retime(self.scene,{'alas':3.4},{'alas':2.4});self.assertAlmostEqual(s['duration'],10.5)
        self.scene['dialogue']=[];self.assertEqual(retime(self.scene,{},{}),self.scene)
    def test_overlap_rejected(self):
        with self.assertRaises(ValueError):retime(self.scene,{'alas':5,'where':1},{'alas':4,'where':1})
    def test_missing_key_is_value_error(self):
        del self.scene['acting']['elisha']
        with self.assertRaises(ValueError):validate_scene(self.scene,self.lines)
    def test_path_escape(self):
        with self.assertRaises(ValueError):local_path(ROOT,'../elsewhere')
if __name__=='__main__':unittest.main()
