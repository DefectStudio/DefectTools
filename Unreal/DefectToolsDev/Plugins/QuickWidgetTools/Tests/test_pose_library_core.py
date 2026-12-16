"""Pure curve-planning regressions against recorded Maya pasteKey semantics."""
from pathlib import Path
from fractions import Fraction
import copy, importlib.util, sys, types, unittest

def load_core():
    previous = {n:sys.modules.get(n) for n in ('unreal','world_space_motion')}
    try:
        sys.modules['unreal']=types.SimpleNamespace(MovieSceneTimeUnit=types.SimpleNamespace(TICK_RESOLUTION='ticks'))
        source=Path(__file__).resolve().parents[1]/'Content'/'Python'
        spec=importlib.util.spec_from_file_location('world_space_motion',source/'world_space_motion.py')
        helper=importlib.util.module_from_spec(spec);sys.modules['world_space_motion']=helper;spec.loader.exec_module(helper)
        spec=importlib.util.spec_from_file_location('python_pose_curve_tests',source/'pose_library_core.py')
        core=importlib.util.module_from_spec(spec);spec.loader.exec_module(core)
        return core
    finally:
        for name,value in previous.items():
            if value is None:sys.modules.pop(name,None)
            else:sys.modules[name]=value
C=load_core()

def row(t,v,attrs=None):return {'time':[t,0.],'value':v,'attrs':attrs or {}}
def curve(pairs):return {'name':'index_01_r_ctrl.Rotation.X','has_default':True,'default':3.,'keys':[row(t,v) for t,v in pairs]}
def pairs(d):return [(r['time'][0]+r['time'][1],r['value']) for r in d['keys']]

class CurveTests(unittest.TestCase):
    def setUp(self):
        self.target=curve([(0,100),(10,110),(12,112),(15,115),(18,118),(20,120),(30,130)])
        self.source=curve([(0,1),(5,2),(10,3)])
    def test_maya_insert_ground_truth(self):
        result=C.prepare_paste(self.target,self.source,10,10,Fraction(1),'Insert')
        self.assertEqual(pairs(result),[(0,100),(10,1),(15,2),(20,3),(22,112),(25,115),(28,118),(30,120),(40,130)])
    def test_maya_merge_ground_truth(self):
        self.assertEqual(pairs(C.prepare_paste(self.target,self.source,10,10,Fraction(1),'Merge')),[(0,100),(10,1),(12,112),(15,2),(18,118),(20,3),(30,130)])
    def test_maya_replace_ground_truth(self):
        self.assertEqual(pairs(C.prepare_paste(self.target,self.source,10,10,Fraction(1),'Replace')),[(0,100),(10,1),(15,2),(20,3),(30,130)])
    def test_inputs_and_defaults_remain_unchanged(self):
        before=copy.deepcopy((self.target,self.source))
        result=C.prepare_paste(self.target,self.source,10,10,Fraction(1),'Insert')
        self.assertEqual((self.target,self.source),before);self.assertEqual(result['default'],3.);self.assertTrue(result['has_default'])
    def test_retained_key_tangent_metadata_not_recalculated(self):
        self.target['keys'][2]['attrs']={'leave_tangent':.375,'tangent_mode':'USER'}
        out=C.prepare_paste(self.target,self.source,10,10,Fraction(1),'Insert')
        self.assertEqual(next(r for r in out['keys'] if r['time'][0]==22)['attrs'],self.target['keys'][2]['attrs'])
    def test_fractional_rate_conversion_preserves_seconds(self):
        out=C.prepare_paste(curve([]),self.source,100,20,Fraction(2),'Merge')
        self.assertEqual(pairs(out),[(100,1),(110,2),(120,3)])
    def test_tangent_retime_matches_unreal_formula(self):
        source=copy.deepcopy(self.source)
        source['keys'][0]['attrs']={'interpolation_mode':'CUBIC','arrive_tangent':2.,'leave_tangent':0.,'leave_tangent_weight':4.}
        out=C.prepare_paste(curve([]),source,0,20,Fraction(2),'Merge')['keys'][0]['attrs']
        self.assertEqual(out['arrive_tangent'],1.);self.assertEqual(out['leave_tangent_weight'],8.)
    def test_collapsed_keys_fail_before_mutation(self):
        with self.assertRaisesRegex(C.PoseLibraryError,'collapses'):
            C.prepare_paste(self.target,self.source,10,1,Fraction(1,20),'Merge')
    def test_insert_overflow_rejected(self):
        with self.assertRaises(C.PoseLibraryError):C.prepare_paste(curve([(2**31-2,1)]),self.source,0,10,Fraction(1),'Insert')
    def test_discrete_cropped_boundaries_hold_prior_value(self):
        out=C._crop_curve(curve([(0,False),(5,True),(10,False)]),2,8,'MovieSceneScriptingBoolChannel')
        self.assertEqual(pairs(out),[(0,False),(3,True),(6,True)])
    def test_linear_cropped_boundaries_reconstruct_values(self):
        source=curve([(0,0),(10,20)])
        for r in source['keys']:r['attrs']={'interpolation_mode':'LINEAR'}
        out=C._crop_curve(source,2,8,'MovieSceneScriptingDoubleChannel')
        self.assertEqual(pairs(out),[(0,4),(6,16)])
    def test_cubic_boundary_derivative_preserved(self):
        source=curve([(0,0),(10,10)])
        for r in source['keys']:r['attrs']={'interpolation_mode':'CUBIC','arrive_tangent':1.,'leave_tangent':1.}
        out=C._crop_curve(source,2,8,'MovieSceneScriptingDoubleChannel')
        self.assertAlmostEqual(out['keys'][0]['value'],2.);self.assertAlmostEqual(out['keys'][0]['attrs']['leave_tangent'],1.)
    def test_weighted_nonkey_boundary_rejected(self):
        source=curve([(0,0),(10,10)])
        source['keys'][0]['attrs']={'interpolation_mode':'CUBIC','tangent_weight_mode':'RCTWM_WEIGHTED_LEAVE'}
        with self.assertRaisesRegex(C.PoseLibraryError,'weighted'):C._crop_curve(source,2,8,'MovieSceneScriptingFloatChannel')
    def test_nonconstant_extrapolation_rejected(self):
        with self.assertRaisesRegex(C.PoseLibraryError,'extrapolation'):C._crop_curve(self.source,-1,9,'MovieSceneScriptingDoubleChannel','LINEAR')
    def test_numeric_revision_and_metadata_checksum_are_deterministic(self):
        a={'kind':'Pose','controls':{'jaw':.2},'schema':1};b={'schema':1,'controls':{'jaw':.2},'kind':'Pose'}
        self.assertEqual(C._digest(a),C._digest(b));b['controls']['jaw']=.3;self.assertNotEqual(C._digest(a),C._digest(b))
    def test_invalid_library_roots_fail_closed(self):
        for root in ('/Engine/PoseLibrary','C:/tmp','/Game/../Other','/Game','/Game/Bad Name'):
            with self.assertRaises(C.PoseLibraryError):C._root(root)
        self.assertEqual(C._root('/Game/Show/PoseLibrary/'),'/Game/Show/PoseLibrary')
    def test_scalar_discrete_and_quaternion_endpoints(self):
        self.assertEqual(C._blend('float',0.,10.,.25),2.5);self.assertFalse(C._blend('bool',False,True,.99));self.assertTrue(C._blend('bool',False,True,1.))
        q=C._slerp([0,0,0,1],[0,0,0,-1],.5);self.assertAlmostEqual(sum(v*v for v in q),1.);self.assertEqual(q,[0.,0.,0.,1.])
    def test_rotator_roll_pitch_yaw_channels_map_without_axis_loss(self):
        records={'hand_l_ikorient_ctrl':{'kind':'rotator'}}
        values={'hand_l_ikorient_ctrl':[11.,22.,33.]}
        for suffix,expected in (('Roll',11.),('Pitch',22.),('Yaw',33.),('X',11.),('Y',22.),('Z',33.)):
            self.assertEqual(C._pose_channel_value('hand_l_ikorient_ctrl.Rotation.'+suffix,records,values),expected)
    def test_default_or_absolute_blend_is_a_base_section(self):
        section=lambda valid,mode:types.SimpleNamespace(get_blend_type=lambda:types.SimpleNamespace(is_valid=valid,blend_type=mode))
        self.assertTrue(C._absolute_base_blend(section(False,'ABSOLUTE')))
        self.assertTrue(C._absolute_base_blend(section(True,'ABSOLUTE')))
    def test_additive_relative_and_override_blends_are_rejected(self):
        for mode in ('ADDITIVE','RELATIVE','ADDITIVE_FROM_BASE','OVERRIDE'):
            section=types.SimpleNamespace(get_blend_type=lambda:types.SimpleNamespace(is_valid=True,blend_type=mode))
            self.assertFalse(C._absolute_base_blend(section))
    def test_axis_mask_export_parser_handles_inherited_and_disabled_axes(self):
        self.assertIsNone(C._parse_exported_axis_mask('Begin Object\nEnd Object'))
        self.assertEqual(C._parse_exported_axis_mask('   TransformMask=(Mask=511)\n'),511)
        self.assertEqual(C._parse_exported_axis_mask('   TransformMask=(Mask=503)\n'),503)
        self.assertEqual(C._parse_exported_axis_mask('   TransformMask=()\n'),0)
    def test_unknown_axis_mask_format_fails_closed(self):
        with self.assertRaises(C.PoseLibraryError):C._parse_exported_axis_mask('TransformMask=(FutureLayout=True)')
    def test_hand_blend_preserves_translation_scale(self):
        a=[1.,2.,3.,0,0,0,1,1,2,3];b=[5,6,7,0,0,1,0,5,6,7]
        out=C._blend('eulertransform',a,b,1.,True)
        self.assertEqual(out[:3],a[:3]);self.assertEqual(out[7:],a[7:]);self.assertEqual(out[3:7],[0.,0.,1.,0.])

if __name__=='__main__':unittest.main()



