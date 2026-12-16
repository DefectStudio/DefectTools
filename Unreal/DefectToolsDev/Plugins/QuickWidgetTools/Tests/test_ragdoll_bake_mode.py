"""Portable contracts for Ragdoll output-mode routing and native FK preflight.

These execute the actual backend functions with small Unreal boundary fakes.
Full skeletal fidelity, live recording and saved reopen require the Unreal suite.
"""
from pathlib import Path
import ast
import copy
import math
import os
import sys
import types
import unittest
from unittest.mock import patch

PLUGIN=Path(os.environ.get('QWT_PLUGIN_ROOT', Path(__file__).resolve().parents[1]))
CORE=PLUGIN/'Content/Python/metahuman_ragdoll_baker.py'
BAKE=PLUGIN/'Content/Python/mhrb_bake.py'

class Vector:
    def __init__(self,x,y,z):self.x,self.y,self.z=x,y,z
    def __iter__(self):return iter((self.x,self.y,self.z))

class SettingsObject:
    def __init__(self):self.values={}
    def set_editor_property(self,name,value):self.values[name]=value
    def get_editor_property(self,name):return self.values[name]

class FakeRig:
    def __init__(self,events=()):self.events=set(events);self.calls=[]
    def supports_event(self,name):self.calls.append(name);return name in self.events

class FakeClass:
    def __init__(self,path,default):self.path,self.default=path,default
    def get_path_name(self):return self.path


def core_functions():
    tree=ast.parse(CORE.read_text(encoding='utf-8'))
    names={'DEFAULTS','BONE_FK_RIG','BONE_FK_MODE','METAHUMAN_MODE'}
    functions={'_validate','effective_rig_path','bake_mode_label','bake_output_directory','show_settings'}
    body=[n for n in tree.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id in names for t in n.targets) or isinstance(n,ast.FunctionDef) and n.name in functions]
    cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='_Controller')
    body += [n for n in cls.body if isinstance(n,ast.FunctionDef) and n.name=='_bake']
    fake=types.SimpleNamespace(Vector=Vector,EditorDialogLibraryObjectDetailsViewOptions=types.SimpleNamespace)
    ns={'unreal':fake,'math':math,'re':__import__('re'),'MHRBSettings':SettingsObject,'_log':lambda value:None}
    exec(compile(ast.Module(body=body,type_ignores=[]),str(CORE),'exec'),ns)
    return ns,fake


def resolver_functions():
    tree=ast.parse(BAKE.read_text(encoding='utf-8'))
    body=[n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='BakeError' or isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='BONE_FK_RIG' for t in n.targets) or isinstance(n,ast.FunctionDef) and n.name=='_rig_class']
    classes={};assets={}
    fake=types.SimpleNamespace(ControlRig=FakeRig,load_class=lambda outer,path:classes.get(path),load_asset=lambda path:assets.get(path),get_default_object=lambda cls:cls.default,log_warning=lambda value:None)
    ns={'unreal':fake}
    exec(compile(ast.Module(body=body,type_ignores=[]),str(BAKE),'exec'),ns)
    return ns,classes,assets


class BakeModeContracts(unittest.TestCase):
    def setUp(self):self.core,self.unreal=core_functions()
    def test_legacy_settings_without_mode_use_bone_fk(self):
        legacy={'rig_path':'/Game/Missing/OldRig','fps':30,'duration_seconds':1.25}
        settings=self.core['_validate'](legacy)
        self.assertEqual(settings['bake_mode'],'BoneFK')
        self.assertEqual(self.core['effective_rig_path'](legacy),'/Script/ControlRig.FKControlRig')
        self.assertEqual(self.core['bake_mode_label'](legacy),'Bone FK')
        self.assertEqual(self.core['bake_output_directory'](legacy),'/Game/RagdollBaker/Bakes/BoneFK')
        self.assertNotIn('bake_mode',legacy)
    def test_approximate_mode_requires_explicit_choice(self):
        settings={'bake_mode':'MetaHumanApproximate','rig_path':'/Game/Custom/BodyRig','output_directory':'/Game/Team/Captures'}
        self.assertEqual(self.core['effective_rig_path'](settings),'/Game/Custom/BodyRig')
        self.assertEqual(self.core['bake_mode_label'](settings),'MetaHuman (Approximate)')
        self.assertEqual(self.core['bake_output_directory'](settings),'/Game/Team/Captures/Bakes/MetaHumanApproximate')
    def test_bone_fk_does_not_require_optional_mh_path(self):
        self.assertEqual(self.core['effective_rig_path']({'rig_path':''}),'/Script/ControlRig.FKControlRig')
        with self.assertRaises(ValueError):self.core['_validate']({'bake_mode':'MetaHumanApproximate','rig_path':''})
    def test_unknown_modes_refuse_instead_of_selecting_mh(self):
        for mode in ('bonefk','MH','',None,True,False):
            with self.subTest(mode=mode),self.assertRaises(ValueError):self.core['_validate']({'bake_mode':mode})
    def test_invalid_boolean_or_fps_does_not_become_truthy_setting(self):
        for key,value in [('automatic_ragdoll','False'),('prefer_fk',1),('reduce_keys',None),('fps',True),('fps',30.5),('fps',0),('fps',241)]:
            with self.subTest(key=key,value=value),self.assertRaises(ValueError):self.core['_validate']({key:value})
    def test_settings_checkbox_converts_to_explicit_persisted_mode(self):
        for initial,new_checkbox,expected in [('BoneFK',False,'MetaHumanApproximate'),('MetaHumanApproximate',True,'BoneFK')]:
            with self.subTest(initial=initial):
                controller=types.SimpleNamespace(settings=self.core['_validate']({'bake_mode':initial}),written=[])
                controller.configure=lambda **kw:controller.written.append(self.core['_validate'](kw))
                self.core['_get']=lambda:controller
                def show(title,obj,opts):
                    self.assertIs(obj.values['bake_mode'],initial=='BoneFK')
                    self.assertIsInstance(obj.values['impulse'],Vector)
                    obj.values['bake_mode']=new_checkbox
                    return True
                self.unreal.EditorDialog=types.SimpleNamespace(show_object_details_view=show)
                self.core['show_settings']()
                self.assertEqual(controller.written[-1]['bake_mode'],expected)
                self.assertEqual(controller.written[-1]['impulse'],[0.,0.,0.])
    def test_cancelled_settings_dialog_does_not_write(self):
        controller=types.SimpleNamespace(settings=self.core['_validate']({}),written=[])
        controller.configure=lambda **kw:controller.written.append(kw)
        self.core['_get']=lambda:controller
        self.unreal.EditorDialog=types.SimpleNamespace(show_object_details_view=lambda *args:False)
        self.core['show_settings']()
        self.assertFalse(controller.written)
    def test_actual_bake_routes_mode_to_matching_class_and_folder(self):
        for mode,path,prefer in [('BoneFK','/Script/ControlRig.FKControlRig',False),('MetaHumanApproximate','/Game/Custom/BodyRig',True)]:
            with self.subTest(mode=mode):
                settings=self.core['_validate']({'bake_mode':mode,'rig_path':'/Game/Custom/BodyRig','output_directory':'/Game/Team'})
                controller=types.SimpleNamespace(capture_settings=settings,settings=settings,pending_sequence='queued',capture_elapsed=1.,last_recording='raw',last_bake='old',last_error='',state='waiting',_write=lambda:None)
                controller._fail=lambda exc:None
                calls=[]
                output=types.SimpleNamespace(get_path_name=lambda:'/Game/Output.Valid')
                module=types.SimpleNamespace(bake_recording=lambda seq,**kw:(calls.append(kw) or output))
                self.core['_save_finalized_recording']=lambda *args,**kw:1.
                with patch.dict(sys.modules,{'mhrb_bake':module}):
                    self.core['_bake'](controller,types.SimpleNamespace(get_path_name=lambda:'/Game/Raw.Source'),save_new_recording=True)
                self.assertEqual(len(calls),1)
                self.assertEqual(calls[0]['rig_path'],path)
                self.assertEqual(calls[0]['output_dir'],'/Game/Team/Bakes/'+mode)
                self.assertIs(calls[0]['prefer_fk'],prefer)
                self.assertEqual(controller.last_bake,'/Game/Output.Valid')
                self.assertEqual(controller.state,'complete')
    def test_timing_guard_still_prevents_any_bake_or_output_replacement(self):
        for duration in (.1,2.667):
            with self.subTest(recorded=duration):
                settings=self.core['_validate']({'fps':30})
                controller=types.SimpleNamespace(capture_settings=settings,settings=settings,pending_sequence='queued',capture_elapsed=1.25,last_recording='raw',last_bake='previous',_write=lambda:None)
                controller._fail=lambda exc:None
                calls=[]
                self.core['_save_finalized_recording']=lambda *args,**kw:duration
                module=types.SimpleNamespace(bake_recording=lambda *args,**kw:calls.append(kw))
                with patch.dict(sys.modules,{'mhrb_bake':module}),self.assertRaisesRegex(RuntimeError,'recorded timing'):
                    self.core['_bake'](controller,types.SimpleNamespace(get_path_name=lambda:'/Game/Raw.Source'),save_new_recording=True)
                self.assertFalse(calls)
                self.assertEqual(controller.last_bake,'previous')


class RigResolverContracts(unittest.TestCase):
    def setUp(self):self.ns,self.classes,self.assets=resolver_functions()
    def test_exact_stock_fk_uses_native_inverse_exception(self):
        rig=FakeRig();cls=FakeClass('/Script/ControlRig.FKControlRig',rig);self.classes[cls.path]=cls
        self.assertIs(self.ns['_rig_class'](cls.path),cls)
        self.assertFalse(rig.calls)
        self.assertIs(self.ns['_rig_class']("Class'/Script/ControlRig.FKControlRig'"),cls)
    def test_other_classes_still_require_inverse_solve(self):
        cls=FakeClass('/Script/Other.CustomFK',FakeRig());self.classes[cls.path]=cls
        with self.assertRaisesRegex(self.ns['BakeError'],'Backwards Solve'):self.ns['_rig_class'](cls.path)
        self.assertEqual(cls.default.calls,['Backwards Solve','Inverse'])
    def test_blueprint_inverse_and_non_rig_gates_are_preserved(self):
        cls=FakeClass('/Game/Rig/Rig_C',FakeRig(('Backwards Solve',)));self.assets['/Game/Rig/Rig']=types.SimpleNamespace(get_control_rig_class=lambda:cls)
        self.assertIs(self.ns['_rig_class']('/Game/Rig/Rig'),cls)
        bad=FakeClass('/Script/Engine.Actor',object());self.classes[bad.path]=bad
        with self.assertRaisesRegex(self.ns['BakeError'],'derived from ControlRig'):self.ns['_rig_class'](bad.path)
    def test_missing_and_face_rigs_refuse(self):
        with self.assertRaises(self.ns['BakeError']):self.ns['_rig_class']('/Game/Missing/Rig')
        cls=FakeClass('/Game/Face_ControlBoard.Face_ControlBoard_C',FakeRig(('Backwards Solve',)));self.classes[cls.path]=cls
        with self.assertRaisesRegex(self.ns['BakeError'],'Facial baking'):self.ns['_rig_class'](cls.path)


if __name__=='__main__':unittest.main(verbosity=2)