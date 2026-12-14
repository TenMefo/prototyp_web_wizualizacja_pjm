import math
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"moduly/przygotowanie"))
from convert import neutral,rest_frame
from geometry import constrain,finger_limits,hand_violation
from skeleton_preview import BONES,DIGITS,joints,interpolate
from motion import continuous_track
import numpy as np


class MotionTests(unittest.TestCase):
    def assert_geometry(self,pose):
        positions=joints(pose)
        self.assertEqual(len(positions),61)
        for name,parent,length in BONES:
            self.assertAlmostEqual(math.dist(positions[name],positions[parent]),length,places=11)
        for name,parent,offset,_ in DIGITS:
            length=math.hypot(*offset) if isinstance(offset,list) else offset
            self.assertAlmostEqual(math.dist(positions[name],positions[parent]),length,places=11)
        self.assertLess(hand_violation(pose),1e-6)

    def test_rest_and_reachable_contacts(self):
        self.assert_geometry(neutral())
        for target in ([0,1.26,-.25],[.06,1.61,-.06],[.42,1.85,-.12],[0,1.0,.05]):
            pose=neutral()
            constrain(pose,{"L":target,"R":[-.1,1.47,-.2]})
            self.assert_geometry(pose)

    def test_fixed_frame_and_dropouts(self):
        t=np.linspace(0,1,16)
        v=[[1,0,0,0],None,[1,0,0,0]]+[None]*9+[[-1,0,0,0],None,[-1,0,0,0],None]
        result=continuous_track(t,v,[1,0,0,0],.06,kind="quaternion")
        for value in result:
            self.assertAlmostEqual(np.linalg.norm(value),1,places=12)
            self.assertAlmostEqual(abs(value[0]),1,places=12)

    def test_finger_limit_and_rest_transition(self):
        pose=neutral();pose["directions"]["thumb2L"]=[-.65,.68,.34]
        pose["directions"]["thumb2L"]=[-v/math.hypot(*pose["directions"]["thumb1L"]) for v in pose["directions"]["thumb1L"]]
        pose["directions"]["index2L"]=[0,0,-1]
        finger_limits(pose["directions"])
        self.assert_geometry(pose)
        a=rest_frame(0);b={**pose,"t":.3}
        mid=interpolate(a,b,.15)
        self.assertAlmostEqual(math.hypot(*mid["rotations"]["handL"]),1)


if __name__=="__main__":unittest.main()
