import tempfile,unittest,json
from pathlib import Path
from PIL import Image,ImageDraw
import numpy as np
from slice_asset_sheet import dematte,layers,slice_sheet
class PipelineTests(unittest.TestCase):
 def test_matte_preserves_enclosed_white(self):
  im=Image.new('RGB',(100,100),'white');d=ImageDraw.Draw(im);d.ellipse((20,20,80,80),fill='#57382d');d.ellipse((36,36,64,64),fill='white');a=np.asarray(dematte(im));self.assertEqual(a[0,0,3],0);self.assertEqual(a[50,50,3],255);self.assertEqual(a[50,50,:3].tolist(),[255]*3)
 def test_antialias_matte(self):
  hi=Image.new('RGB',(400,400),'white');d=ImageDraw.Draw(hi);d.ellipse((61,61,339,339),fill='#57382d');a=np.asarray(dematte(hi.resize((100,100),Image.Resampling.LANCZOS)));m=(a[:,:,3]>10)&(a[:,:,3]<230);self.assertGreater(m.sum(),0);self.assertLess(np.median(a[m,:3]),160)
 def test_tint_alpha(self):
  a=Image.new('RGBA',(32,32));d=ImageDraw.Draw(a);d.rectangle((4,4,26,26),fill='#bc8054',outline='#382d2b',width=3);base,ink=layers(a,'#bc8054',True);np.testing.assert_array_equal(np.asarray(base)[:,:,3],np.asarray(a)[:,:,3]);self.assertEqual(np.asarray(ink)[0,0,3],0);self.assertGreater(np.asarray(ink)[4,4,3],100)
 def test_transparent_source(self):
  a=Image.new('RGBA',(8,8),(95,50,40,137));np.testing.assert_array_equal(np.asarray(dematte(a)),np.asarray(a))
 def test_region_and_component_detection(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d);a=Image.new('RGB',(120,80),'white');dr=ImageDraw.Draw(a);dr.rectangle((10,10,35,50),fill='#bc8054');dr.ellipse((65,12,110,66),fill='#534f67');a.save(p/'sheet.png');m=slice_sheet(p/'sheet.png',p/'auto');self.assertEqual(len(m['parts']),2);self.assertFalse(m['parts'][0]['calibrated']);cfg={'parts':[{'id':'head','box':[0,0,50,70],'tintChannel':'skin','pivotNormalized':[.5,.5],'drawSize':[50,70]}]};m=slice_sheet(p/'sheet.png',p/'named',cfg,padding=5);q=m['parts'][0];self.assertEqual(q['width'],60);self.assertEqual(q['pivotNormalized'],[.5,.5]);self.assertEqual(q['drawSize'],[60,80]);self.assertTrue((p/'named'/q['fileInk']).exists())
if __name__=='__main__':unittest.main()
