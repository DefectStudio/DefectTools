"""Portable Unreal Editor Python World Space Baker for QuickWidget.
Save immutable world motion; Apply zeroes the chosen parent control values and
rebakes hips/IK motion without moving initial control offsets or parent scales.
Saved helper assets remain portable, and source animation is never autosaved.
"""
from __future__ import annotations
from contextlib import nullcontext
from datetime import datetime, timezone
from fractions import Fraction
import hashlib,json,math,re,traceback,uuid
import unreal
SCHEMA=2
META='QW_WorldSpaceMotion'
CACHE_ROOT='/Game/WorldSpaceBakerV2/Caches'
TICKS=unreal.MovieSceneTimeUnit.TICK_RESOLUTION
_JOBS={}
_LAST_JOB=None
_ACTIVE=None
_MAX_JOB_HISTORY=20
class WorldSpaceMotionError(RuntimeError):pass

def _require(value,message):
 if not value:raise WorldSpaceMotionError(message)
 return value

def _path(obj):return obj.get_path_name() if obj is not None else None

def _serial(v):
 if v is None or isinstance(v,(str,bool,int,float)):return v
 if isinstance(v,(list,tuple)):return [_serial(x) for x in v]
 if isinstance(v,dict):return {str(k):_serial(x) for k,x in v.items()}
 return str(v)

def _json(v):return json.dumps(_serial(v),sort_keys=True,separators=(',',':'),allow_nan=False)
def _digest(v):return hashlib.sha256(_json(v).encode()).hexdigest()
def _guid(b):return str(unreal.GuidLibrary.conv_guid_to_string(b.get_id()))
def _ed():return unreal.LevelSequenceEditorBlueprintLibrary

def _focused():
 s=_ed().get_focused_level_sequence()
 _require(s,'Open and focus the animation Level Sequence first.')
 _require(not _ed().is_playing(),'Pause Sequencer first.')
 _require(not _ed().is_level_sequence_locked(),'Unlock the focused sequence first.')
 return s

def focused_rigs():return [p.control_rig for p in unreal.ControlRigSequencerLibrary.get_control_rigs(_focused()) if p.control_rig]

def _resolve_rig(seq,rig=None,binding_id=None):
 proxies=list(unreal.ControlRigSequencerLibrary.get_control_rigs(seq))
 if rig is not None:matches=[p for p in proxies if p.control_rig==rig or _path(p.control_rig)==str(rig)]
 elif binding_id:
  matches=[p for p in proxies for b in seq.get_bindings() if p.track in list(b.get_tracks()) and _guid(b)==binding_id]
 else:
  matches=[p for p in proxies if p.control_rig.current_control_selection()]
  if not matches and len(proxies)==1:matches=proxies
 _require(len(matches)==1,'Choose controls on exactly one character rig, or pass an explicit rig.')
 p=matches[0];bs=[b for b in seq.get_bindings() if p.track in list(b.get_tracks())]
 _require(len(bs)==1,'Rig must resolve to one binding in the focused sequence.')
 return p.control_rig,p.track,bs[0]

def selected_controls(rig=None):
 r,_,_=_resolve_rig(_focused(),rig);h=r.get_hierarchy();result=[]
 # MetaHuman IK selection automatically includes scalar UI proxies (stretch,
 # softness, keep-aligned). The artist selected motion controls; ignore these
 # associated non-transform proxies only for automatic UI selection.
 for raw in r.current_control_selection():
  n=str(raw);typ=str(h.get_control_settings(_key(n)).control_type).lower().replace('_','')
  if any(t in typ for t in ('transform','position','rotator','scale')):result.append(n)
 return result

def _component(seq,binding):
 bid=seq.get_binding_id(binding)
 objects=list(_ed().get_bound_objects(bid))
 if not objects:
  world=unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).get_editor_world()
  objects=list(seq.locate_bound_objects(binding,world))
 cs=[]
 for o in objects:
  if isinstance(o,unreal.SceneComponent):cs.append(o)
  elif isinstance(o,unreal.Actor):cs+=list(o.get_components_by_class(unreal.SkeletalMeshComponent))
 _require(len(cs)==1,'Binding must resolve to one live skeletal/scene component. Wait for the character to spawn.')
 return cs[0]

def _key(name):return unreal.RigElementKey(name=str(name),type=unreal.RigElementType.CONTROL)

def _control_names(rig,controls,protected):
 h=rig.get_hierarchy();existing={str(k.name):k for k in h.get_controls()}
 _require(protected in existing,'Protected mover "%s" is not a control on this rig. Pick its exact name.'%protected)
 names=list(dict.fromkeys(str(n) for n in (controls if controls is not None else selected_controls(rig))))
 excluded=[n for n in names if n==protected];names=[n for n in names if n!=protected]
 _require(names,'Select at least one transform control other than the protected mover.')
 for n in names:
  _require(n in existing,'Missing control: '+n)
  typ=str(h.get_control_settings(existing[n]).control_type).lower().replace('_','')
  _require(any(t in typ for t in ('transform','position','rotator','scale')),'Unsupported transform control: '+n+' '+typ)
 order={str(k.name):i for i,k in enumerate(h.get_controls())}
 names.sort(key=lambda n:(len(h.get_parents(existing[n],True)),order[n]))
 return names,excluded

def _rate(v):return Fraction(int(v.numerator),int(v.denominator))
def _round(v):return math.floor(v+Fraction(1,2))

def _sample_ticks(seq,start,end,step=None):
 start=seq.get_playback_start() if start is None else int(start)
 end=seq.get_playback_end()-1 if end is None else int(end)
 _require(end>=start,'End must be at or after Start. Both endpoints are included.')
 _require(start>=seq.get_playback_start() and end<seq.get_playback_end(),'Range must be within the focused sequence playback range.')
 ratio=_rate(seq.get_tick_resolution())/_rate(seq.get_display_rate());a,b=_round(start*ratio),_round(end*ratio)
 if step is None:frames=[_round(f*ratio) for f in range(start,end+1)]
 else:
  step=int(step);_require(step>0,'Sample step ticks must be positive.');frames=list(range(a,b+1,step))
  if not frames or frames[-1]!=b:frames.append(b)
 _require(len(frames)==len(set(frames)),'Tick resolution is too low for the requested samples.')
 return start,end,frames

def _params(tick):
 base=math.floor(float(tick));sub=float(tick)-base
 p=unreal.MovieSceneSequencePlaybackParams();p.frame=unreal.FrameTime(frame_number=unreal.FrameNumber(base),sub_frame=sub)
 p.position_type=unreal.MovieScenePositionType.FRAME
 return p

def _get_tick():
 f=_ed().get_local_position(TICKS).frame
 return int(f.frame_number.value),float(f.sub_frame)

def _set_tick(tick):_ed().set_local_position(_params(tick),TICKS)

def _evaluate(tick,evaluator=None):
 if evaluator:evaluator(tick);return
 for _ in range(3):
  _set_tick(tick)
  _ed().force_update()

def _transform_data(t):
 v=[float(t.translation.x),float(t.translation.y),float(t.translation.z),float(t.rotation.x),float(t.rotation.y),float(t.rotation.z),float(t.rotation.w),float(t.scale3d.x),float(t.scale3d.y),float(t.scale3d.z)]
 _require(all(math.isfinite(x) for x in v),'Nonfinite transform encountered.')
 return v

def _transform(v):
 t=unreal.Transform();t.translation=unreal.Vector(*v[:3]);t.rotation=unreal.Quat(*v[3:7]);t.scale3d=unreal.Vector(*v[7:10])
 return t

def _component_world(c):
 t=c.get_world_transform();s=[float(t.scale3d.x),float(t.scale3d.y),float(t.scale3d.z)]
 _require(min(s)>0 and max(s)-min(s)<.00001,'Nonuniform/negative component scale can introduce shear and is unsupported.')
 return t

def _nested():
 return _ed().get_current_level_sequence()!=_ed().get_focused_level_sequence()


def _require_active_nested_frame(seq):
 if not _nested():return
 # A stale spawnable can remain bound after a subsequence stops evaluating.
 # Check its exclusive playback end and the first subsection in root time.
 frame=sum(_get_tick())*_rate(seq.get_display_rate())/_rate(seq.get_tick_resolution())
 hierarchy=list(_ed().get_sub_sequence_hierarchy())
 _require(hierarchy and all(s and s.is_active() for s in hierarchy),'The focused animation subsequence is inactive.')
 root=_ed().get_current_level_sequence();outer=hierarchy[0]
 position=_ed().get_global_position(TICKS).frame
 root_frame=(position.frame_number.value+position.sub_frame)*_rate(root.get_display_rate())/_rate(root.get_tick_resolution())
 _require(seq.get_playback_start()<=frame<seq.get_playback_end() and
          (not outer.has_start_frame() or root_frame>=outer.get_start_frame()) and
          (not outer.has_end_frame() or root_frame<outer.get_end_frame()),
          'Capture range includes an inactive subsequence frame. Use its active range and Save again.')


def _refresh_physical(rig,controls):
 # This provider ticks the bound skeletal mesh, so control and bone reads
 # below come from the same evaluated pose, including additive layers.
 seq=_focused();_require(controls,'No controls to evaluate.')
 _require_active_nested_frame(seq)
 tick=_get_tick()[0]
 transforms=unreal.ControlRigSequencerLibrary.get_control_rig_world_transforms(
  seq,rig,str(controls[0]),[unreal.FrameNumber(tick)],TICKS)
 _require(len(transforms)==1,'Control Rig has no live binding at frame tick '+str(tick)+'. Check the focused shot and capture range.')
 return transforms[0]

def _read_world(rig,component,controls):
 _refresh_physical(rig,controls)
 h=rig.get_hierarchy();p=_component_world(component)
 return {n:_transform_data(unreal.MathLibrary.compose_transforms(h.get_global_transform(_key(n)),p)) for n in controls}

def _delta(a,b):
 p=math.sqrt(sum((x-y)**2 for x,y in zip(a[:3],b[:3])));qa,qb=a[3:7],b[3:7]
 den=math.sqrt(sum(x*x for x in qa)*sum(x*x for x in qb))
 angle=math.degrees(2*math.acos(min(1.0,abs(sum(x*y for x,y in zip(qa,qb)))/den))) if den else 180.
 return p,angle,max(abs(x-y) for x,y in zip(a[7:],b[7:]))

_KEY_ATTRS=('interpolation_mode','tangent_mode','arrive_tangent','leave_tangent','tangent_weight_mode','arrive_tangent_weight','leave_tangent_weight')

def _channel_record(ch):
 keys=[]
 for k in ch.get_keys():
  t=k.get_time(time_unit=TICKS);value=k.get_value()
  # Sequencer canonicalizes signed zero in values and auto tangents when
  # adjacent keys change. Compare those zeros numerically in curve snapshots.
  if isinstance(value,float) and value==0.0:value=0.0
  row={'time':[int(t.frame_number.value),float(t.sub_frame)],'value':value,'attrs':{}}
  for a in _KEY_ATTRS:
   if hasattr(k,'get_'+a):
    attr=getattr(k,'get_'+a)()
    row['attrs'][a]=0.0 if isinstance(attr,float) and attr==0.0 else attr
  keys.append(row)
 hd=bool(ch.has_default()) if hasattr(ch,'has_default') else False
 default=ch.get_default() if hd else None
 # UE's scripting SetDefault normalizes -0.0 to +0.0 immediately. Compare
 # ONLY zero DEFAULTS numerically; nonzero defaults and all tangent/weight
 # attributes remain exact. Cache-manifest checksums are unchanged.
 if isinstance(default,float) and default==0.0:default=0.0
 return {'name':str(ch.channel_name),'keys':keys,'has_default':hd,'default':default}

def _sections(seq):return [s for t in list(seq.get_tracks())+[t for b in seq.get_bindings() for t in b.get_tracks()] for s in t.get_sections()]

def _section_record(s):return {'has_start':s.has_start_frame(),'start':s.get_start_frame() if s.has_start_frame() else None,'has_end':s.has_end_frame(),'end':s.get_end_frame() if s.has_end_frame() else None,'active':s.is_active(),'locked':s.is_locked()}

def _snapshot(seq):
 data={'channels':{},'sections':{},'sequence':seq}
 for s in _sections(seq):
  p=_path(s);data['sections'][p]={'object':s,'record':_section_record(s)}
  try:chs=s.get_all_channels()
  except Exception:chs=[]
  for i,ch in enumerate(chs):data['channels'][p+'|'+str(i)+'|'+str(ch.channel_name)]={'object':ch,'section':s,'record':_channel_record(ch)}
 return data

def _records(s):return {'sections':{k:v['record'] for k,v in s['sections'].items()},'channels':{k:v['record'] for k,v in s['channels'].items()}}
def _fingerprint(s):return _digest(_records(s))
def _protected_records(s,n):return {k:v['record'] for k,v in s['channels'].items() if v['record']['name'].split('.')[0]==n}

def _restore_channel(ch,row):
 keys={}
 for key in ch.get_keys():
  time=key.get_time(time_unit=TICKS)
  keys[(int(time.frame_number.value),float(time.sub_frame))]=key
 expected={tuple(record['time']):record for record in row['keys']}
 for time,key in keys.items():
  if time not in expected:ch.remove_key(key)
 restored=[]
 for time,record in expected.items():
  key=keys.get(time)
  if key is None:
   key=ch.add_key(unreal.FrameNumber(time[0]),record['value'],sub_frame=time[1],time_unit=TICKS)
  elif key.get_value()!=record['value']:key.set_value(record['value'])
  restored.append((key,record))
 # Adding or removing one key can recalculate its neighbors' tangents.
 for key,record in restored:
  for attr,value in record['attrs'].items():
   if getattr(key,'get_'+attr)()!=value:getattr(key,'set_'+attr)(value)


def _restore_snapshot(before):
 for v in before['sections'].values():
  s,r=v['object'],v['record'];current=_section_record(s)
  if current==r:continue
  s.modify()
  if current['has_start']!=r['has_start']:s.set_start_frame_bounded(r['has_start'])
  if current['has_end']!=r['has_end']:s.set_end_frame_bounded(r['has_end'])
  if r['has_start'] and current['start']!=r['start']:s.set_start_frame(r['start'])
  if r['has_end'] and current['end']!=r['end']:s.set_end_frame(r['end'])
  if current['active']!=r['active']:s.set_is_active(r['active'])
  if current['locked']!=r['locked']:s.set_is_locked(r['locked'])
 for v in before['channels'].values():
  if _digest(_channel_record(v['object']))!=_digest(v['record']):_restore_channel(v['object'],v['record'])
 # AddKeyInChannel broadcasts OnChannelChangedWithTime. Control Rig can
 # resynchronize a channel's default while another axis receives keys. Restore
 # defaults only AFTER all keys/attributes on all channels are complete.
 for v in before['channels'].values():
  ch,row=v['object'],v['record']
  hd=bool(ch.has_default()) if hasattr(ch,'has_default') else False
  if row['has_default']:
   if not hd or _digest(ch.get_default())!=_digest(row['default']):ch.set_default(row['default'])
  elif hd and hasattr(ch,'remove_default'):ch.remove_default()
 _ed().force_update()
 _require(_fingerprint(before)==_fingerprint(_snapshot(before['sequence'])),'ROLLBACK FAILED: original curve records differ. Do not save this animation; reload the unchanged source.')

def _assert_scope(before,after,section,controls,a,b,protected):
 _require(_protected_records(before,protected),'Protected mover has no inspectable channels; cannot prove it is unchanged.')
 _require(_digest(_protected_records(before,protected))==_digest(_protected_records(after,protected)),'Protected mover curves changed.')
 _require(_digest({k:v['record'] for k,v in before['sections'].items()})==_digest({k:v['record'] for k,v in after['sections'].items()}),'A section boundary/state changed.')
 _require(before['channels'].keys()==after['channels'].keys(),'Channel structure changed unexpectedly.')
 for ident,old in before['channels'].items():
  new=after['channels'][ident];allowed=old['section']==section and old['record']['name'].split('.')[0] in controls
  if not allowed:_require(_digest(old['record'])==_digest(new['record']),'Unselected channel changed: '+ident)
  else:
   def outside(r):return [k for k in r['keys'] if not a<=k['time'][0]+k['time'][1]<=b]
   _require(_digest(outside(old['record']))==_digest(outside(new['record'])),'Keys/tangents outside range changed: '+ident)
   _require(old['record']['has_default']==new['record']['has_default'] and old['record']['default']==new['record']['default'],'Curve default changed: '+ident)
def _load_cache(cache_asset):
 asset=unreal.load_asset(cache_asset) if isinstance(cache_asset,str) else cache_asset
 _require(isinstance(asset,unreal.LevelSequence),'Choose a World Space Motion cache LevelSequence asset.')
 raw=unreal.EditorAssetLibrary.get_metadata_tag(asset,META);_require(raw,'Selected sequence has no World Space Motion capture data.')
 data=json.loads(raw);checksum=data.pop('checksum',None)
 _require(checksum==_digest(data),'Capture metadata checksum failed. Recapture instead of editing the immutable cache.')
 data['checksum']=checksum;_require(data.get('schema')==SCHEMA,'Unsupported capture schema version.')
 return asset,data

def inspect_cache(cache_asset):
 asset,d=_load_cache(cache_asset)
 return {'cache_asset':_path(asset),'sequence':d['sequence'],'binding_guid':d['binding_guid'],'protected_mover':d['protected_mover'],'controls':d['controls'],'start_frame':d['start_frame'],'end_frame':d['end_frame'],'samples':len(d['ticks']),'immutable':True,'includes_scale':True}

def list_caches(sequence=None):
 sequence=sequence or _focused();result=[]
 if not unreal.EditorAssetLibrary.does_directory_exist(CACHE_ROOT):return result
 for path in unreal.EditorAssetLibrary.list_assets(CACHE_ROOT,recursive=True,include_folder=False):
  try:
   d=inspect_cache(path)
   if d['sequence']==_path(sequence):result.append(d)
  except Exception:pass
 return result

def _persist_cache(ctx):
 seq,d=ctx['sequence'],ctx['data'];base=re.sub(r'[^A-Za-z0-9_]+','_',ctx.get('cache_name') or seq.get_name()+'_WorldMotion')
 package=ctx['cache_path'].rstrip('/');_require(package.startswith('/Game/'),'Capture assets must use a project /Game path.')
 tools=unreal.AssetToolsHelpers.get_asset_tools();unique,name=tools.create_unique_asset_name(package+'/'+base,'')
 cache=tools.create_asset(name,unique.rsplit('/',1)[0],unreal.LevelSequence,unreal.LevelSequenceFactoryNew());_require(cache,'Could not create the capture asset.')
 cache.set_display_rate(seq.get_display_rate());cache.set_tick_resolution_directly(seq.get_tick_resolution())
 cache.set_playback_start(d['start_frame']);cache.set_playback_end(d['end_frame']+1)
 actors=unreal.get_editor_subsystem(unreal.EditorActorSubsystem);helpers=[]
 try:
  with unreal.ScopedEditorTransaction('Create world motion capture helpers'):
   cache.modify()
   for n in d['controls']:
    actor=actors.spawn_actor_from_class(unreal.TargetPoint,unreal.Vector(0,0,0));_require(actor and actor.root_component,'Could not create reference locator.')
    actor.set_actor_label('WorldMotion_'+n)
    actor.set_editor_property('tags',[unreal.Name('QW_WSM_CACHE_'+str(d.get('capture_id',''))),unreal.Name('QW_WSM_CTRL_'+n)])
    try:actor.set_editor_property('is_editor_only_actor',True)
    except Exception:pass
    try:binding=cache.add_spawnable_from_instance(actor)
    finally:actors.destroy_actor(actor)
    binding.set_name('World Motion | '+n);track=binding.add_track(unreal.MovieScene3DTransformTrack);section=track.add_section();section.set_range(d['start_frame'],d['end_frame']+1)
    chs=section.get_all_channels();_require(len(chs)>=9,'Helper transform track is missing channels.')
    previous_rotation=None
    for i,tick in enumerate(d['ticks']):
     t=_transform(d['samples'][n][i]);rot=t.rotation.rotator();rotation=[rot.roll,rot.pitch,rot.yaw]
     if previous_rotation is not None:rotation=[a+360.0*round((b-a)/360.0) for a,b in zip(rotation,previous_rotation)]
     previous_rotation=rotation
     values=[t.translation.x,t.translation.y,t.translation.z]+rotation+[t.scale3d.x,t.scale3d.y,t.scale3d.z]
     for ch,value in zip(chs[:9],values):ch.add_key(unreal.FrameNumber(tick),float(value),time_unit=TICKS,interpolation=unreal.MovieSceneKeyInterpolation.LINEAR)
    helpers.append({'control':n,'binding_guid':_guid(binding)})
   d['helpers']=helpers;d['checksum']=_digest(d);unreal.EditorAssetLibrary.set_metadata_tag(cache,META,_json(d))
  _require(unreal.EditorAssetLibrary.save_loaded_asset(cache,only_if_is_dirty=False),'Could not save capture asset.')
 except Exception:
  unreal.EditorAssetLibrary.delete_asset(_path(cache));raise
 return {'cache_asset':_path(cache),'controls':list(d['controls']),'samples':len(d['ticks']),'start_frame':d['start_frame'],'end_frame':d['end_frame'],'protected_mover':d['protected_mover'],'source_sequence_saved':False,'excluded_controls':ctx['excluded'],'message':'Captured immutable world motion. Edit the protected mover, then Apply this cache.'}

def _capture_context(rig,controls,protected_mover,start_frame,end_frame,cache_name,cache_path,sample_step_ticks,**_):
 seq=_focused();rig,track,binding=_resolve_rig(seq,rig);_require(protected_mover,'Choose the exact world mover/root control to protect.')
 names,excluded=_control_names(rig,controls,str(protected_mover));start,end,ticks=_sample_ticks(seq,start_frame,end_frame,sample_step_ticks)
 component=_component(seq,binding);h=rig.get_hierarchy()
 d={'schema':SCHEMA,'created_utc':datetime.now(timezone.utc).isoformat(),'sequence':_path(seq),'binding_guid':_guid(binding),'rig_class':_path(rig.get_class()),'controls':names,'control_types':{n:str(h.get_control_settings(_key(n)).control_type) for n in names},'protected_mover':str(protected_mover),'start_frame':start,'end_frame':end,'display_rate':[seq.get_display_rate().numerator,seq.get_display_rate().denominator],'tick_resolution':[seq.get_tick_resolution().numerator,seq.get_tick_resolution().denominator],'ticks':ticks,'samples':{n:[] for n in names},'preserve_scale':True,'helper_policy':'Immutable metadata is authoritative; locator tracks are reference display only.'}
 return {'sequence':seq,'rig':rig,'track':track,'binding':binding,'component':component,'data':d,'before':_snapshot(seq),'original_tick':sum(_get_tick()),'cache_name':cache_name,'cache_path':cache_path,'excluded':excluded}

def _sample_capture(ctx,index):
 values=_read_world(ctx['rig'],ctx['component'],ctx['data']['controls'])
 for n in values:ctx['data']['samples'][n].append(values[n])

def capture_sync(rig=None,controls=None,protected_mover=None,start_frame=None,end_frame=None,cache_name=None,cache_path=CACHE_ROOT,sample_step_ticks=None,evaluator=None,**options):
 ctx=_capture_context(rig,controls,protected_mover,start_frame,end_frame,cache_name,cache_path,sample_step_ticks,**options)
 try:
  for i,tick in enumerate(ctx['data']['ticks']):_evaluate(tick,evaluator);_sample_capture(ctx,i)
  _require(_fingerprint(ctx['before'])==_fingerprint(_snapshot(ctx['sequence'])),'Capture changed source curves; no cache saved.')
  return _persist_cache(ctx)
 finally:
  if _ed().get_focused_level_sequence()==ctx['sequence']:_evaluate(ctx['original_tick'],evaluator)

def _resolve_section(track,destination_section,d):
 sections=list(track.get_sections())
 if isinstance(destination_section,str):
  destination_section=next((s for s in sections if _path(s)==destination_section),None);_require(destination_section,'Chosen destination section no longer exists.')
 if destination_section is None:
  _require(len(sections)==1,'Rig has multiple sections. Explicitly select the existing destination base section before Apply.');destination_section=sections[0]
 _require(destination_section in sections,'Destination section does not belong to this rig.')
 _require(destination_section.is_active() and not destination_section.is_locked(),'Destination section must be active and unlocked.')
 _require((not destination_section.has_start_frame() or d['start_frame']>=destination_section.get_start_frame()) and (not destination_section.has_end_frame() or d['end_frame']<destination_section.get_end_frame()),'Destination section must cover the complete capture range.')
 return destination_section

def _apply_context(cache_asset,rig,destination_section,position_tolerance_cm,rotation_tolerance_degrees,scale_tolerance,**_):
 seq=_focused();_require(not seq.is_read_only(),'Focused animation sequence is read-only. Make an editable copy before Apply.');asset,d=_load_cache(cache_asset);_require(_path(seq)==d['sequence'],'Focus the original animation subsequence recorded by this cache.')
 rig,track,binding=_resolve_rig(seq,rig,d['binding_guid']);_require(_path(rig.get_class())==d['rig_class'],'Target rig class/profile differs from capture.')
 _require(_guid(binding)==d['binding_guid'],'Capture belongs to a different character binding.')
 _require([seq.get_display_rate().numerator,seq.get_display_rate().denominator]==d['display_rate'] and [seq.get_tick_resolution().numerator,seq.get_tick_resolution().denominator]==d['tick_resolution'],'Sequence frame rates changed since capture. Recapture first.')
 names,_=_control_names(rig,d['controls'],d['protected_mover']);h=rig.get_hierarchy()
 for n in names:_require(str(h.get_control_settings(_key(n)).control_type)==d['control_types'][n],'Control type changed: '+n)
 section=_resolve_section(track,destination_section,d);before=_snapshot(seq)
 _require(_protected_records(before,d['protected_mover']),'Protected mover channels cannot be inspected; Apply is disabled.')
 return {'sequence':seq,'rig':rig,'track':track,'binding':binding,'component':_component(seq,binding),'cache':asset,'data':d,'section':section,'before':before,'original_tick':sum(_get_tick()),'global_samples':{n:[] for n in names},'position_tolerance':float(position_tolerance_cm),'rotation_tolerance':float(rotation_tolerance_degrees),'scale_tolerance':float(scale_tolerance),'applied':False,'verification':{'max_position_error_cm':0.,'max_rotation_error_degrees':0.,'max_scale_error':0.,'samples_checked':0}}

def _sample_component(ctx,index):
 _refresh_physical(ctx['rig'],ctx['data']['controls'])
 parent=_component_world(ctx['component'])
 for n in ctx['data']['controls']:ctx['global_samples'][n].append(unreal.MathLibrary.make_relative_transform(_transform(ctx['data']['samples'][n][index]),parent))

def _write_apply(ctx):
 _require(_fingerprint(ctx['before'])==_fingerprint(_snapshot(ctx['sequence'])),'Animation changed while preparing Apply. Start again.')
 names=ctx['data']['controls'];ticks=ctx['data']['ticks'];frames=[unreal.FrameNumber(t) for t in ticks];arrays=[]
 for n in names:
  row=unreal.ArrayOfRigControlTransforms();row.control_name=n;row.transforms=ctx['global_samples'][n];arrays.append(row)
 # Transactions never span Slate ticks. If delayed verification fails, restore
 # explicit channel records, not an arbitrary last transaction owned by a user.
 try:
  with unreal.ScopedEditorTransaction('Apply captured world motion'):
   ctx['sequence'].modify();ctx['track'].modify();ctx['section'].modify();ctx['rig'].modify();ctx['rig'].get_hierarchy().modify()
   for v in ctx['before']['channels'].values():
    if v['section']==ctx['section'] and v['record']['name'].split('.')[0] in names:
     for key in list(v['object'].get_keys()):
      t=key.get_time(time_unit=TICKS)
      if ticks[0]<=t.frame_number.value+t.sub_frame<=ticks[-1]:v['object'].remove_key(key)
   ctx['applied']=True
   ok=unreal.ControlRigSequencerLibrary.batch_set_control_transforms(ctx['sequence'],ctx['rig'],arrays,frames,unreal.ControlRigTransformSpace.GLOBAL,ctx['section'],TICKS)
   _require(ok,'Native Control Rig batch bake failed.')
   _assert_scope(ctx['before'],_snapshot(ctx['sequence']),ctx['section'],names,ticks[0],ticks[-1],ctx['data']['protected_mover'])
  ctx['postwrite_fingerprint']=_fingerprint(_snapshot(ctx['sequence']))
 except Exception:
  _restore_snapshot(ctx['before']);ctx['applied']=False;raise

def _verify_sample(ctx,index):
 actual=_read_world(ctx['rig'],ctx['component'],ctx['data']['controls'])
 for n,value in actual.items():
  dp,da,ds=_delta(ctx['data']['samples'][n][index],value);s=ctx['verification']
  s['max_position_error_cm']=max(s['max_position_error_cm'],dp);s['max_rotation_error_degrees']=max(s['max_rotation_error_degrees'],da);s['max_scale_error']=max(s['max_scale_error'],ds);s['samples_checked']+=1
  _require(dp<=ctx['position_tolerance'] and da<=ctx['rotation_tolerance'] and ds<=ctx['scale_tolerance'],'World match failed for %s at tick %d: %.6f cm, %.6f degrees, scale %.6f. Bake rolled back.'%(n,ctx['data']['ticks'][index],dp,da,ds))

def _finish_apply(ctx):
 d=ctx['data'];_assert_scope(ctx['before'],_snapshot(ctx['sequence']),ctx['section'],d['controls'],d['ticks'][0],d['ticks'][-1],d['protected_mover'])
 return {'cache_asset':_path(ctx['cache']),'controls':d['controls'],'protected_mover':d['protected_mover'],'destination_section':_path(ctx['section']),'verification':ctx['verification'],'protected_mover_unchanged':True,'source_sequence_saved':False,'helpers_retained':True,'message':'World motion restored and verified. Protected mover unchanged. Save the animation sequence when ready.'}

def apply_sync(cache_asset,rig=None,destination_section=None,position_tolerance_cm=.01,rotation_tolerance_degrees=.01,scale_tolerance=.0001,evaluator=None,**options):
 ctx=_apply_context(cache_asset,rig,destination_section,position_tolerance_cm,rotation_tolerance_degrees,scale_tolerance,**options)
 try:
  for i,tick in enumerate(ctx['data']['ticks']):_evaluate(tick,evaluator);_sample_component(ctx,i)
  _write_apply(ctx)
  for i,tick in enumerate(ctx['data']['ticks']):_evaluate(tick,evaluator);_verify_sample(ctx,i)
  return _finish_apply(ctx)
 except Exception:
  if ctx['applied']:_restore_snapshot(ctx['before']);ctx['applied']=False
  raise
 finally:
  if _ed().get_focused_level_sequence()==ctx['sequence']:_evaluate(ctx['original_tick'],evaluator)
class _Job:
 def __init__(self,kind,ctx,settle_ticks=2):
  self.kind=kind;self.ctx=ctx;self.id=uuid.uuid4().hex;self.handle=None;self.index=0;self.wait=0;self.settle=max(2,int(settle_ticks));self.phase='capture' if kind=='capture' else 'prepare';self.cancelled=False;self.expected_tick=None;self._busy=False
  self.info={'id':self.id,'state':'running','progress':0.,'message':'Preparing '+kind,'error':None,'cache_asset':None,'result':None}
 def start(self):
  self.handle=unreal.register_slate_post_tick_callback(self.tick)
  return dict(self.info)
 def stop(self,state,error=None,result=None):
  if self.handle is not None:unreal.unregister_slate_post_tick_callback(self.handle);self.handle=None
  if state!='succeeded' and self.ctx.get('applied'):
   try:_restore_snapshot(self.ctx['before']);self.ctx['applied']=False
   except Exception as exc:error=str(error)+'; ROLLBACK FAILED: '+str(exc)
  try:
   if _ed().get_focused_level_sequence()==self.ctx['sequence']:
    _set_tick(self.ctx['original_tick']);_ed().force_update()
  except Exception:pass
  self.info.update(state=state,error=error,result=result,progress=1. if state=='succeeded' else self.info['progress'])
  self.info['message']=result['message'] if result else str(error or 'Cancelled; original animation restored.')
  if result:self.info['cache_asset']=result.get('cache_asset')
  global _ACTIVE
  if _ACTIVE==self.id:_ACTIVE=None
  # Completed status/history stays small: release curves, samples and UObject refs.
  self.ctx=None
 def tick(self,delta_seconds):
  # Asset creation/saving, force_update and progress dialogs can pump Slate.
  # Never re-enter sampling, writing or finalization from those nested ticks.
  if self._busy or self.info['state']!='running':return
  self._busy=True
  try:self._tick_once(delta_seconds)
  finally:self._busy=False
 def _tick_once(self,delta_seconds):
  try:
   if self.cancelled:self.stop('cancelled');return
   _require(_focused()==self.ctx['sequence'],'Focused sequence changed during operation.')
   if self.phase=='prepare' and self.ctx.get('layer_sections'):
    self.info['message']='Baking evaluated layers to an Animation Sequence and restoring world motion.'
    self.ctx['check_cancelled']=lambda: _require(not self.cancelled,'Cancelled; original animation restored.')
    result=_run_layered_apply(self.ctx)
    self.stop('succeeded',result=result);return
   ticks=self.ctx['data']['ticks'];count=len(ticks)
   if self.index>=count:
    if self.phase=='capture':
     _require(_fingerprint(self.ctx['before'])==_fingerprint(_snapshot(self.ctx['sequence'])),'Source animation changed during Capture; no cache saved.')
     self.stop('succeeded',result=_persist_cache(self.ctx));return
    if self.phase=='prepare':
     _write_apply(self.ctx);self.phase='verify';self.index=0;self.expected_tick=None;return
    self.stop('succeeded',result=_finish_apply(self.ctx));return
   tick=ticks[self.index]
   if self.expected_tick is None:
    _set_tick(tick);_ed().force_update();self.expected_tick=tick;self.wait=self.settle;return
   _require(abs(_get_tick()[0]-self.expected_tick)<=1,'Playhead changed during operation. Wait for Capture/Apply to finish before editing.')
   if self.wait>0:self.wait-=1;return
   if self.phase=='capture':_sample_capture(self.ctx,self.index)
   elif self.phase=='prepare':_sample_component(self.ctx,self.index)
   else:_verify_sample(self.ctx,self.index)
   self.index+=1;self.expected_tick=None;offset=.5 if self.phase=='verify' else 0
   self.info['progress']=offset+(.5 if self.kind=='apply' else 1.)*self.index/count
   self.info['message']='%s: sample %d / %d'%(self.phase.capitalize(),self.index,count)
  except Exception as exc:
   if self.cancelled and str(exc)=='Cancelled; original animation restored.':
    self.stop('cancelled')
   else:
    unreal.log_error('World Space Motion: '+traceback.format_exc());self.stop('failed',str(exc))

def _start(kind,ctx,settle_ticks):
 global _ACTIVE,_LAST_JOB
 _require(_ACTIVE is None,'A world-motion job is already running. Wait or Cancel first.')
 job=_Job(kind,ctx,settle_ticks);_JOBS[job.id]=job;_ACTIVE=job.id;_LAST_JOB=job.id
 for old_id in list(_JOBS):
  if len(_JOBS)<=_MAX_JOB_HISTORY:break
  if old_id!=_ACTIVE and _JOBS[old_id].info['state']!='running':_JOBS.pop(old_id)
 return job.start()

def capture(rig=None,controls=None,protected_mover=None,start_frame=None,end_frame=None,cache_name=None,cache_path=CACHE_ROOT,sample_step_ticks=None,settle_ticks=2,**options):
 _require(_ACTIVE is None,'Another world-motion job is running.')
 ctx=_capture_context(rig,controls,protected_mover,start_frame,end_frame,cache_name,cache_path,sample_step_ticks,**options)
 return _start('capture',ctx,settle_ticks)

def apply(cache_asset,rig=None,destination_section=None,position_tolerance_cm=None,rotation_tolerance_degrees=None,scale_tolerance=.0001,settle_ticks=2,**options):
 _require(_ACTIVE is None,'Another world-motion job is running.')
 ctx=_apply_context(cache_asset,rig,destination_section,position_tolerance_cm,rotation_tolerance_degrees,scale_tolerance,**options)
 return _start('apply',ctx,settle_ticks)

def status(job_id=None):
 identity=job_id or _LAST_JOB
 return dict(_JOBS[identity].info) if identity in _JOBS else {'id':None,'state':'idle','progress':0.,'message':'Select controls and the protected mover, then Capture.','error':None,'cache_asset':None,'result':None}

def cancel(job_id=None):
 identity=job_id or _ACTIVE
 if identity in _JOBS and _JOBS[identity].info['state']=='running':_JOBS[identity].cancelled=True;return True
 return False

def validate_capture(cache_asset):return inspect_cache(cache_asset)
def capture_selected(**kwargs):return capture(**kwargs)
def apply_capture(cache_asset,**kwargs):return apply(cache_asset,**kwargs)
# V2: automatic parent normalization. The proven sampler, reentrancy guard,
# exact curve snapshots/rollback, and async job lifecycle above are retained.
import base64,zlib
DEFAULT_ZERO_PARENTS=['global_ctrl','root_ctrl','body_offset_ctrl']
ATTACHMENT_TAG='QW_WorldSpaceMotionHelperAttachment'
_HELPER_TRACK_NAME='World Space Baker Helpers'
_V1_PERSIST=_persist_cache
_V1_LOAD=_load_cache
_V1_SAMPLE_CAPTURE=_sample_capture
_V1_APPLY_CONTEXT=_apply_context

def _names(values):
 if isinstance(values,str):values=[v.strip() for v in values.split(',') if v.strip()]
 return list(dict.fromkeys(str(v) for v in (values or [])))

def _axes(value):
 if value is None:return ['x','y','z']
 if isinstance(value,str):
  if value.lower() in ('all','xyz'):return ['x','y','z']
  value=[a for a in value.lower() if a in 'xyz']
 result=[a for a in ('x','y','z') if a in [str(v).lower() for v in value]]
 return result

def _kind(rig,name):return str(rig.get_hierarchy().get_control_settings(_key(name)).control_type).lower().replace('_','')

def _is_transform(rig,name):return any(t in _kind(rig,name) for t in ('transform','position','rotator','scale'))

def auto_controls(rig=None,zero_parents=None):
 rig,_,_=_resolve_rig(_focused(),rig);h=rig.get_hierarchy();zero=set(_names(DEFAULT_ZERO_PARENTS if zero_parents is None else zero_parents));result=[]
 for key in h.get_controls():
  n=str(key.name);low=n.lower()
  is_ik=low.endswith('_ctrl') and ('_ik_' in low or '_ik_ctrl' in low or '_ikorient_' in low or '_pv_' in low or 'pole' in low)
  if n not in zero and (low=='body_ctrl' or is_ik) and _is_transform(rig,n):result.append(n)
 _require('body_ctrl' in result,'This rig has no body_ctrl hips control. Use explicit selected controls for another rig profile.')
 return _control_names(rig,result,None)[0]

def _control_names(rig,controls,protected):
 h=rig.get_hierarchy();existing={str(k.name):k for k in h.get_controls()}
 if protected:_require(protected in existing,'Protected mover is not a control on this rig: '+protected)
 names=_names(controls if controls is not None else selected_controls(rig));excluded=[n for n in names if n==protected];names=[n for n in names if n!=protected]
 _require(names,'Select at least one transform control to preserve.')
 for n in names:
  _require(n in existing,'Missing control: '+n)
  _require(_is_transform(rig,n),'Unsupported transform control: '+n+' '+_kind(rig,n))
 order={str(k.name):i for i,k in enumerate(h.get_controls())};names.sort(key=lambda n:(len(h.get_parents(existing[n],True)),order[n]))
 return names,excluded

def _local_value_data(rig,name):
 h=rig.get_hierarchy();value=h.get_control_value(_key(name));typ=_kind(rig,name)
 if 'eulertransform' in typ:
  v=unreal.RigHierarchy.get_euler_transform_from_control_value(value)
  return [float(v.location.x),float(v.location.y),float(v.location.z),float(v.rotation.roll),float(v.rotation.pitch),float(v.rotation.yaw),float(v.scale.x),float(v.scale.y),float(v.scale.z)]
 if 'transform' in typ:
  v=unreal.RigHierarchy.get_transform_from_control_value(value);r=v.rotation.rotator()
  return [float(v.translation.x),float(v.translation.y),float(v.translation.z),float(r.roll),float(r.pitch),float(r.yaw),float(v.scale3d.x),float(v.scale3d.y),float(v.scale3d.z)]
 raise WorldSpaceMotionError('Parent zero requires a transform control: '+name)

def _range_mode(value):
 v=re.sub(r'[^a-z]','',str(value or 'time_slider').lower())
 return {'timeslider':'time_slider','startend':'start_end','curvelength':'curve_length'}.get(v,v)

def _resolve_range(seq,rig,track,names,mode,range_mode,start,end):
 if str(mode).lower()=='pose':
  tick=_round(Fraction(str(sum(_get_tick()))));ratio=_rate(seq.get_display_rate())/_rate(seq.get_tick_resolution());f=_round(tick*ratio)
  return f,f,[tick]
 rm=_range_mode(range_mode)
 if rm=='time_slider':
  start=int(_ed().get_selection_range_start());stop=int(_ed().get_selection_range_end())
  if stop>start:end=stop-1
  else:start=seq.get_playback_start();end=seq.get_playback_end()-1
 elif rm=='curve_length':
  times=[]
  for s in track.get_sections():
   for c in s.get_all_channels():
    if str(c.channel_name).split('.')[0] in names:
     times += [int(k.get_time(time_unit=TICKS).frame_number.value) for k in c.get_keys()]
  _require(times,'Selected controls contain no animation keys for Curve Length.')
  ratio=_rate(seq.get_display_rate())/_rate(seq.get_tick_resolution())
  start=max(seq.get_playback_start(),math.floor(min(times)*ratio));end=min(seq.get_playback_end(),math.ceil(max(times)*ratio))
 elif rm!='start_end':raise WorldSpaceMotionError('Unknown range mode: '+str(range_mode))
 return _range_ticks(seq,start,end) if rm=='curve_length' else _sample_ticks(seq,start,end)

def _capture_context(rig,controls,protected_mover,start_frame,end_frame,cache_name,cache_path,sample_step_ticks,
                     zero_parents=None,preset='body_ik',mode='Anim',range_mode='time_slider',translation_axes=None,rotation_axes=None,**_):
 seq=_focused();rig,track,binding=_resolve_rig(seq,rig)
 zero=_names(([] if protected_mover else DEFAULT_ZERO_PARENTS) if zero_parents is None else zero_parents)
 _require(not protected_mover or protected_mover not in zero,'A protected mover cannot also be zeroed.')
 existing={str(k.name) for k in rig.get_hierarchy().get_controls()}
 for n in zero:
  _require(n in existing,'Missing parent control to zero: '+n);_local_value_data(rig,n)
 if controls is None:controls=auto_controls(rig,zero) if str(preset).lower()=='body_ik' else selected_controls(rig)
 names,excluded=_control_names(rig,controls,protected_mover);excluded += [n for n in names if n in zero];names=[n for n in names if n not in zero]
 _require(names,'No motion controls remain after excluding parent controls.')
 mode='Pose' if str(mode).lower()=='pose' else 'Anim';start,end,ticks=_resolve_range(seq,rig,track,names,mode,range_mode,start_frame,end_frame)
 if mode=='Anim' and sample_step_ticks is not None:start,end,ticks=_range_ticks(seq,start,end,sample_step_ticks)
 component=_component(seq,binding);h=rig.get_hierarchy();bone_names=[str(component.get_bone_name(i)) for i in range(component.get_num_bones())]
 d={'schema':SCHEMA,'capture_id':uuid.uuid4().hex,'created_utc':datetime.now(timezone.utc).isoformat(),'sequence':_path(seq),'binding_guid':_guid(binding),'rig_class':_path(rig.get_class()),'controls':names,'control_types':{n:str(h.get_control_settings(_key(n)).control_type) for n in names},'protected_mover':protected_mover,'zero_parents':zero,'parent_original_values':{n:[] for n in zero},'parent_initial_local_transforms':{n:_transform_data(h.get_local_transform(_key(n),True)) for n in zero},'mode':mode,'range_mode':_range_mode(range_mode),'translation_axes':_axes(translation_axes),'rotation_axes':_axes(rotation_axes),'start_frame':start,'end_frame':end,'display_rate':[seq.get_display_rate().numerator,seq.get_display_rate().denominator],'tick_resolution':[seq.get_tick_resolution().numerator,seq.get_tick_resolution().denominator],'ticks':ticks,'samples':{n:[] for n in names},'bone_names':bone_names,'bone_samples':{n:[] for n in bone_names},'bone_policy':'Verify every skeletal body bone except the nondeforming root reference, which may change when zeroing global/root controls.','preserve_scale':True,'helper_policy':'Immutable metadata is authoritative; locator tracks are visual references only.'}
 return {'sequence':seq,'rig':rig,'track':track,'binding':binding,'component':component,'data':d,'before':_snapshot(seq),'original_tick':sum(_get_tick()),'cache_name':cache_name,'cache_path':cache_path,'excluded':excluded}

def _sample_capture(ctx,index):
 _V1_SAMPLE_CAPTURE(ctx,index);d=ctx['data'];c=ctx['component']
 for n in d['zero_parents']:d['parent_original_values'][n].append(_local_value_data(ctx['rig'],n))
 for n in d['bone_names']:d['bone_samples'][n].append(_transform_data(c.get_socket_transform(n,unreal.RelativeTransformSpace.RTS_WORLD)))

def _load_cache(cache_asset):return _V1_LOAD(cache_asset)

def _decode_bones(d):
 if d.get('bone_samples_zlib'):
  return json.loads(zlib.decompress(base64.b64decode(d['bone_samples_zlib'])).decode())
 return d.get('bone_samples',{})

def _own_attachments(seq,asset):
 result=[]
 for t in seq.get_tracks():
  for s in t.get_sections():
   if hasattr(s,'get_sequence') and s.get_sequence()==asset and unreal.EditorAssetLibrary.get_metadata_tag(s,ATTACHMENT_TAG)==_path(asset):result.append((t,s))
 return result

def _attach_cache(seq,asset,d):
 existing=_own_attachments(seq,asset)
 if existing:return existing[0][1]
 with unreal.ScopedEditorTransaction('Show world motion helpers'):
  seq.modify();tracks=[t for t in seq.get_tracks() if t.get_class()==unreal.MovieSceneSubTrack.static_class() and str(t.get_display_name())==_HELPER_TRACK_NAME]
  track=tracks[0] if tracks else seq.add_track(unreal.MovieSceneSubTrack);track.modify();track.set_display_name(_HELPER_TRACK_NAME)
  section=track.add_section();section.set_sequence(asset);section.set_range(d['start_frame'],d['end_frame']+1)
  unreal.EditorAssetLibrary.set_metadata_tag(section,ATTACHMENT_TAG,_path(asset))
 _ed().force_update()
 return section

def _persist_cache(ctx):
 d=ctx['data']
 if 'bone_samples' in d:d['bone_samples_zlib']=base64.b64encode(zlib.compress(_json(d.pop('bone_samples')).encode(),6)).decode('ascii')
 result=_V1_PERSIST(ctx);asset=unreal.load_asset(result['cache_asset']);_attach_cache(ctx['sequence'],asset,d)
 result.update(zero_parents=d['zero_parents'],mode=d['mode'],translation_axes=d['translation_axes'],rotation_axes=d['rotation_axes'],helpers_attached=True,
  message='Saved world motion. Apply automatically zeros '+', '.join(d['zero_parents'])+' and restores hips/IK motion. Save the source sequence to share helper attachment.')
 return result

def inspect_cache(cache_asset):
 asset,d=_load_cache(cache_asset)
 return {'cache_asset':_path(asset),'sequence':d['sequence'],'binding_guid':d['binding_guid'],'protected_mover':d.get('protected_mover'),'zero_parents':d.get('zero_parents',[]),'controls':d['controls'],'mode':d.get('mode','Anim'),'range_mode':d.get('range_mode'),'translation_axes':d.get('translation_axes',['x','y','z']),'rotation_axes':d.get('rotation_axes',['x','y','z']),'start_frame':d['start_frame'],'end_frame':d['end_frame'],'samples':len(d['ticks']),'immutable':True,'includes_scale':True}
def _range_ticks(seq,start,end,step=None):
 start=int(start);end=int(end)
 _require(seq.get_playback_start()<=start<=end<=seq.get_playback_end(),'Range is outside playback plus its one terminal guard frame.')
 ratio=_rate(seq.get_tick_resolution())/_rate(seq.get_display_rate());a,b=_round(start*ratio),_round(end*ratio)
 if step is None:ticks=[_round(f*ratio) for f in range(start,end+1)]
 else:
  step=int(step);_require(step>0,'Sample step must be positive.');ticks=list(range(a,b+1,step))
  if ticks[-1]!=b:ticks.append(b)
 _require(len(ticks)==len(set(ticks)),'Tick resolution is too low for sampling.')
 return start,end,ticks

def _terminal_key_exists(seq,track,names):
 end_tick=_round(seq.get_playback_end()*_rate(seq.get_tick_resolution())/_rate(seq.get_display_rate()))
 return any(int(k.get_time(time_unit=TICKS).frame_number.value)==end_tick for s in track.get_sections() for c in s.get_all_channels() if str(c.channel_name).split('.')[0] in names for k in c.get_keys())

# Range resolver uses the original range rules, with a deliberate terminal
# guard for whole-playback Time Slider and actual Curve Length terminal keys.
_ORDINARY_RANGE=_resolve_range

def _resolve_range(seq,rig,track,names,mode,range_mode,start,end):
 if str(mode).lower()=='pose':return _ORDINARY_RANGE(seq,rig,track,names,mode,range_mode,start,end)
 rm=_range_mode(range_mode)
 if rm=='time_slider':
  a=int(_ed().get_selection_range_start());stop=int(_ed().get_selection_range_end())
  if stop>a:return _range_ticks(seq,a,stop-1)
  return _full_playback(seq,track,names)
 if rm=='start_end':return _range_ticks(seq,seq.get_playback_start() if start is None else start,seq.get_playback_end()-1 if end is None else end)
 a,b,ticks=_ORDINARY_RANGE(seq,rig,track,names,mode,range_mode,start,end)
 if _nested() and b==seq.get_playback_end():return _range_ticks(seq,a,b-1)
 return a,b,ticks


def _full_playback(seq,track,names):
 end=seq.get_playback_end()
 # A standalone sequence can carry a terminal guard key. Its nested
 # subsection is inactive at its exclusive end even if that key exists.
 terminal=not _nested() and _terminal_key_exists(seq,track,names)
 return _range_ticks(seq,seq.get_playback_start(),end if terminal else end-1)


def _apply_destination(seq,track,requested,d):
 sections=list(track.get_sections())
 active=[s for s in sections if s.is_active() and
         (not s.has_start_frame() or s.get_start_frame()<=d['end_frame']) and
         (not s.has_end_frame() or s.get_end_frame()>d['start_frame'])]
 absolute=unreal.MovieSceneBlendType.ABSOLUTE
 additive=unreal.MovieSceneBlendType.ADDITIVE
 blend_types={s:s.get_blend_type() for s in active}
 layers=[s for s,blend in blend_types.items() if blend.is_valid and blend.blend_type==additive]
 if not layers:
  if requested is None and len(active)==1:
   blend=blend_types[active[0]]
   if blend.is_valid and blend.blend_type==absolute:requested=active[0]
  return _resolve_section(track,requested,d),()
 if isinstance(requested,str):requested=next((s for s in sections if _path(s)==requested),requested)
 _require(requested is None or requested in sections,'Selected section belongs to another Control Rig.')
 base=[s for s,blend in blend_types.items() if blend.is_valid and blend.blend_type==absolute]
 _require(len(base)==1 and len(active)==1+len(layers),
          'Layer rebake requires one Absolute base and additive Control Rig layers.')
 _require(all(not s.is_locked() for s in active),'Unlock the active Control Rig layers before Apply.')
 _require(d.get('mode')=='Anim','Use Anim mode to flatten additive Control Rig layers.')
 _require(d['ticks']==_full_playback(seq,track,d['controls'])[2],
          'Flattening requires Save and Apply across the full playback range. Clear the time selection and use Time Slider.')
 _require(set(d['translation_axes'])==set(d['rotation_axes'])=={'x','y','z'},
          'Choose T All and R All to verify the flattened layers against the saved body motion.')
 return _resolve_section(track,base[0],d),tuple(active)


def _mix_world(saved,current,t_axes,r_axes):
 result=list(saved)
 for i,a in enumerate(('x','y','z')):
  if a not in t_axes:result[i]=current[i]
 if set(r_axes)!={'x','y','z'}:
  if not r_axes:result[3:7]=current[3:7]
  else:
   s=_transform(saved).rotation.rotator();c=_transform(current).rotation.rotator()
   v=[s.roll,s.pitch,s.yaw];u=[c.roll,c.pitch,c.yaw]
   for i,a in enumerate(('x','y','z')):
    if a not in r_axes:v[i]=u[i]
   q=unreal.Rotator(pitch=v[1],yaw=v[2],roll=v[0]).quaternion();result[3:7]=[q.x,q.y,q.z,q.w]
 return result

def _apply_context(cache_asset,rig,destination_section,position_tolerance_cm,rotation_tolerance_degrees,scale_tolerance,
                   zero_parents=None,mode=None,range_mode=None,start_frame=None,end_frame=None,translation_axes=None,rotation_axes=None,destination_frame=None,**_):
 seq=_focused();_require(not seq.is_read_only(),'Focused sequence is read-only.');asset,original=_load_cache(cache_asset)
 _require(_path(seq)==original['sequence'],'Focus the animation sequence recorded by this cache.')
 rig,track,binding=_resolve_rig(seq,rig,original['binding_guid']);_require(_guid(binding)==original['binding_guid'],'Cache belongs to a different character binding.')
 _require(_path(rig.get_class())==original['rig_class'],'Rig class/profile changed since Save.')
 _require([seq.get_display_rate().numerator,seq.get_display_rate().denominator]==original['display_rate'] and [seq.get_tick_resolution().numerator,seq.get_tick_resolution().denominator]==original['tick_resolution'],'Sequence frame rates changed since Save.')
 if mode:_require(str(mode).lower()==original.get('mode','Anim').lower(),'Saved cache mode differs. Select its Anim/Pose mode or Save a new cache.')
 zero=list(original.get('zero_parents',[]))
 if zero_parents is not None:_require(_names(zero_parents)==zero,'Parents differ from Saved cache. Save a new cache first.')
 names,_=_control_names(rig,original['controls'],original.get('protected_mover'));h=rig.get_hierarchy()
 for n in names:_require(str(h.get_control_settings(_key(n)).control_type)==original['control_types'][n],'Control type changed: '+n)
 for n in zero:_local_value_data(rig,n)
 d=json.loads(json.dumps(original));bones=_decode_bones(original)
 if original.get('mode')=='Pose':
  tick=_round(Fraction(str(sum(_get_tick())))) if destination_frame is None else _round(int(destination_frame)*_rate(seq.get_tick_resolution())/_rate(seq.get_display_rate()))
  d['ticks']=[tick];d['start_frame']=d['end_frame']=_round(tick*_rate(seq.get_display_rate())/_rate(seq.get_tick_resolution()));indices=[0]
 else:
  if range_mode is not None or start_frame is not None or end_frame is not None:
   a,b,requested=_resolve_range(seq,rig,track,names,'Anim',range_mode or 'start_end',start_frame,end_frame)
   _require(a>=original['start_frame'] and b<=original['end_frame'],'Requested Apply range is outside Saved samples; Save again for a larger range.')
   ratio=_rate(seq.get_tick_resolution())/_rate(seq.get_display_rate());lo,hi=_round(a*ratio),_round(b*ratio);indices=[i for i,t in enumerate(original['ticks']) if lo<=t<=hi]
   _require(indices and original['ticks'][indices[0]]==lo and original['ticks'][indices[-1]]==hi,'Saved sampling does not include the Apply boundary frames.')
   d['ticks']=[original['ticks'][i] for i in indices];d['start_frame']=a;d['end_frame']=b
  else:
   _require(not _nested() or d['end_frame']<seq.get_playback_end(),
            'The old capture includes the inactive subsequence end. Choose its active Apply range or Save again.')
   indices=list(range(len(original['ticks'])))
 d['samples']={n:[original['samples'][n][i] for i in indices] for n in names}
 bones={n:[values[i] for i in indices] for n,values in bones.items()}
 d['translation_axes']=_axes(original.get('translation_axes') if translation_axes is None else translation_axes)
 d['rotation_axes']=_axes(original.get('rotation_axes') if rotation_axes is None else rotation_axes)
 _require(d['translation_axes'] or d['rotation_axes'],'Select at least one translation or rotation axis.')
 section,layers=_apply_destination(seq,track,destination_section,d);before=_snapshot(seq)
 if layers:_require(bones,'Save a new capture with body joint samples before flattening layers.')
 if d.get('protected_mover'):_require(_protected_records(before,d['protected_mover']),'Protected mover channels cannot be inspected.')
 # Moving animation into the normalized IK hierarchy can amplify numerical
 # error around a straight limb. Keep the control gate and caller-supplied
 # tolerances strict, with a sub-millimeter default for layered mesh bones.
 position=.01 if position_tolerance_cm is None else float(position_tolerance_cm)
 rotation=.01 if rotation_tolerance_degrees is None else float(rotation_tolerance_degrees)
 bone_position=.02 if layers and position_tolerance_cm is None else position
 bone_rotation=.02 if layers and rotation_tolerance_degrees is None else rotation
 return {'sequence':seq,'rig':rig,'track':track,'binding':binding,'component':_component(seq,binding),'cache':asset,'data':d,'bone_samples':bones,'section':section,'layer_sections':layers,'before':before,'original_tick':sum(_get_tick()),'global_samples':{n:[] for n in names},'desired_world_samples':{n:[] for n in names},'parent_scales':{n:[] for n in zero},'position_tolerance':position,'rotation_tolerance':rotation,'bone_position_tolerance':bone_position,'bone_rotation_tolerance':bone_rotation,'scale_tolerance':float(scale_tolerance),'applied':False,'verification':{'max_position_error_cm':0.,'max_rotation_error_degrees':0.,'max_scale_error':0.,'samples_checked':0,'bone_samples_checked':0,'bone_position_tolerance_cm':bone_position,'bone_rotation_tolerance_degrees':bone_rotation,'max_bone_position_error_cm':0.,'max_bone_rotation_error_degrees':0.,'parents_zero_samples_checked':0}}

def _sample_component(ctx,index):
 _refresh_physical(ctx['rig'],ctx['data']['controls'])
 if _nested() and not ctx.get('needs_local_keys'):
  root=_ed().get_current_level_sequence()
  frame=_ed().get_global_position(TICKS).frame
  ctx['needs_local_keys']=(_rate(root.get_tick_resolution())!=_rate(ctx['sequence'].get_tick_resolution()) or
                           abs(frame.frame_number.value+frame.sub_frame-sum(_get_tick()))>.001)
 for n in ctx['data'].get('zero_parents',[]):ctx['parent_scales'][n].append(_local_value_data(ctx['rig'],n)[6:9])


def _use_local_keys(ctx):
 # Retain the rig's native control setter when root and focused time agree.
 # The fallback writes exact local key times on shifted/nested instances.
 return bool(ctx.get('needs_local_keys'))


def _hold_native_controls(ctx):
 tick=ctx.get('guard_tick')
 if tick is None:return
 last=ctx['data']['ticks'][-1];names=set(ctx['data']['controls'])
 for channel in ctx['section'].get_all_channels():
  if str(channel.channel_name).split('.')[0] not in names:continue
  if not isinstance(channel,(unreal.MovieSceneScriptingFloatChannel,unreal.MovieSceneScriptingDoubleChannel)):continue
  values=[k.get_value() for k in channel.get_keys()
          if k.get_time(time_unit=TICKS).frame_number.value==last]
  if values:channel.add_key(unreal.FrameNumber(tick),values[-1],time_unit=TICKS,interpolation=unreal.MovieSceneKeyInterpolation.LINEAR)


def _parent_axis(name,parent):
 if not name.startswith(parent+'.'):return False
 remainder=name[len(parent)+1:]
 return remainder.startswith('Location.') or remainder.startswith('Rotation.')

def _assert_apply_scope(ctx,after):
 before=ctx['before'];d=ctx['data'];parents=d.get('zero_parents',[]);a,b=d['ticks'][0],ctx.get('guard_tick',d['ticks'][-1])
 _require(before['channels'].keys()==after['channels'].keys(),'Unexpected channel structure change.')
 _require(_digest({k:v['record'] for k,v in before['sections'].items()})==_digest({k:v['record'] for k,v in after['sections'].items()}),'A section range/state changed.')
 for ident,old in before['channels'].items():
  new=after['channels'][ident];name=old['record']['name'];control=name.split('.')[0]
  allowed=old['section']==ctx['section'] and (control in d['controls'] or any(_parent_axis(name,n) for n in parents))
  if not allowed:_require(_digest(old['record'])==_digest(new['record']),'Unselected control or parent scale changed: '+name)
  else:
   outside=lambda row:[k for k in row['keys'] if not a<=k['time'][0]+k['time'][1]<=b]
   _require(_digest(outside(old['record']))==_digest(outside(new['record'])),'Keys/tangents outside Apply range changed: '+name)
   _require(old['record']['has_default']==new['record']['has_default'] and old['record']['default']==new['record']['default'],'Curve default changed: '+name)
 if d.get('protected_mover'):_require(_digest(_protected_records(before,d['protected_mover']))==_digest(_protected_records(after,d['protected_mover'])),'Protected legacy mover changed.')

def _zero_parent_curves(ctx):
 d=ctx['data'];parents=d.get('zero_parents',[]);ticks=d['ticks']
 if 'guard_tick' in ctx:ticks=[*ticks,ctx['guard_tick']]
 for n in parents:
  channels=[v for v in ctx['before']['channels'].values() if v['section']==ctx['section'] and _parent_axis(v['record']['name'],n)]
  _require(len(channels)==6,'Parent requires all six local T/R channels on destination section: '+n)
  for v in channels:
   for k in list(v['object'].get_keys()):
    t=k.get_time(time_unit=TICKS)
    if ticks[0]<=t.frame_number.value+t.sub_frame<=ticks[-1]:v['object'].remove_key(k)
   for tick in ticks:v['object'].add_key(unreal.FrameNumber(tick),0.,time_unit=TICKS,interpolation=unreal.MovieSceneKeyInterpolation.LINEAR)


def _write_apply(ctx):
 _require(_fingerprint(ctx['before'])==_fingerprint(_snapshot(ctx['sequence'])),'Animation changed while preparing Apply.')
 d=ctx['data'];names=d['controls'];ticks=d['ticks']
 layered=bool(ctx['layer_sections']);local_write=_use_local_keys(ctx)
 check=ctx.get('check_cancelled',lambda:None)
 try:
  transaction=nullcontext() if layered else unreal.ScopedEditorTransaction('Zero parents and restore world motion')
  with transaction:
   for obj in (ctx['sequence'],ctx['track'],ctx['section'],ctx['rig'],ctx['rig'].get_hierarchy()):obj.modify()
   if local_write:
    import world_space_motion_local_keys
    writer=world_space_motion_local_keys.LocalKeyWriter(ctx['rig'],ctx['section'],names)
   ctx['applied']=True;_zero_parent_curves(ctx)
   # Solve hips and IK after zeroing the actual parent value curves. Keep
   # initial offsets and scale, and express each target in the live component.
   for i,tick in enumerate(ticks):
    check();_evaluate(tick,ctx.get('evaluator'));_refresh_physical(ctx['rig'],names)
    parent=_component_world(ctx['component']);h=ctx['rig'].get_hierarchy();targets={}
    for n in names:
     current=_transform_data(unreal.MathLibrary.compose_transforms(h.get_global_transform(_key(n)),parent))
     desired=_mix_world(d['samples'][n][i],current,d['translation_axes'],d['rotation_axes'])
     ctx['desired_world_samples'][n].append(desired)
     targets[n]=unreal.MathLibrary.make_relative_transform(_transform(desired),parent)
    if local_write:writer.sample(tick,targets)
    else:
     for n in names:ctx['global_samples'][n].append(targets[n])
   if local_write:
    if 'guard_tick' in ctx:writer.hold(ctx['guard_tick'])
    writer.write()
   else:
    for v in ctx['before']['channels'].values():
     if v['section']==ctx['section'] and v['record']['name'].split('.')[0] in names:
      for key in list(v['object'].get_keys()):
       t=key.get_time(time_unit=TICKS)
       if ticks[0]<=t.frame_number.value+t.sub_frame<=ticks[-1]:v['object'].remove_key(key)
    arrays=[]
    for n in names:
     row=unreal.ArrayOfRigControlTransforms();row.control_name=n;row.transforms=ctx['global_samples'][n];arrays.append(row)
    frames=[unreal.FrameNumber(t) for t in ticks]
    _require(unreal.ControlRigSequencerLibrary.batch_set_control_transforms(ctx['sequence'],ctx['rig'],arrays,frames,unreal.ControlRigTransformSpace.GLOBAL,ctx['section'],TICKS),'Native motion rebake failed.')
    _hold_native_controls(ctx)
   _restore_channel_defaults(ctx['before'])
   _restore_outside_tangents(ctx)
   _assert_apply_scope(ctx,_snapshot(ctx['sequence']))
 except Exception:
  if not layered and ctx['applied']:_restore_snapshot(ctx['before']);ctx['applied']=False
  raise


def _unrelated_records(snapshot,sections):
 excluded={_path(s) for s in sections}
 return _records({
  'sections':{k:v for k,v in snapshot['sections'].items() if k not in excluded},
  'channels':{k:v for k,v in snapshot['channels'].items() if _path(v['section']) not in excluded},
 })


def _run_layered_apply(ctx):
 import world_space_motion_layers
 original=ctx['before'];base=ctx['section'];state=None
 seq=ctx['sequence'];evaluator=ctx.get('evaluator');ticks=ctx['data']['ticks']
 check=ctx.get('check_cancelled',lambda:None)
 with unreal.ScopedEditorTransaction('Flatten Control Rig layers and restore world motion'):
  try:
   for i,tick in enumerate(ticks):
    check();_evaluate(tick,evaluator);_sample_component(ctx,i)
   _require(_fingerprint(original)==_fingerprint(_snapshot(seq)),'Animation changed while preparing the layer bake.')
   state=world_space_motion_layers.prepare(ctx)
   ctx['before']=_snapshot(seq)
   if state.get('guard_tick') is not None:ctx['guard_tick']=state['guard_tick']
   _write_apply(ctx)
   for i,tick in enumerate(ticks):
    check();_evaluate(tick,evaluator);_verify_sample(ctx,i)
   result=_finish_apply(ctx)
   others=_unrelated_records(original,ctx['layer_sections'])
   _require(_digest(others)==_digest(_unrelated_records(_snapshot(seq),(*ctx['layer_sections'],ctx['section']))),
            'A section outside the flattened Control Rig layers changed.')
   world_space_motion_layers.commit(state)
   ctx['applied']=False
  except Exception:
   if state is not None:world_space_motion_layers.rollback(state)
   ctx['before']=original;ctx['section']=base;ctx['applied']=False
   _require(_fingerprint(original)==_fingerprint(_snapshot(seq)),
            'Layer rollback could not restore the original sections. Reload the sequence before saving.')
   raise
 result['layers_flattened']=len(ctx['layer_sections'])
 result['layer_bake']=state['evidence']
 result['message']='Rebaked %d Control Rig layers into one section. '%result['layers_flattened']+result['message']
 return result


def _verify_sample(ctx,index):
 d=ctx['data'];actual=_read_world(ctx['rig'],ctx['component'],d['controls']);stats=ctx['verification']
 for n,value in actual.items():
  expected=ctx['desired_world_samples'][n][index];dp,da,ds=_delta(expected,value)
  stats['max_position_error_cm']=max(stats['max_position_error_cm'],dp);stats['max_rotation_error_degrees']=max(stats['max_rotation_error_degrees'],da);stats['max_scale_error']=max(stats['max_scale_error'],ds);stats['samples_checked']+=1
  _require(dp<=ctx['position_tolerance'] and da<=ctx['rotation_tolerance'] and ds<=ctx['scale_tolerance'],'World motion mismatch for '+n+' at tick '+str(d['ticks'][index]))
 for n in d.get('zero_parents',[]):
  value=_local_value_data(ctx['rig'],n);stats['parents_zero_samples_checked']+=1
  _require(max(abs(v) for v in value[:6])<.0001,'Parent local CONTROL VALUE is not zero: '+n)
  _require(max(abs(a-b) for a,b in zip(value[6:9],ctx['parent_scales'][n][index]))<=ctx['scale_tolerance'],'Parent scale changed: '+n)
 if set(d['translation_axes'])=={'x','y','z'} and set(d['rotation_axes'])=={'x','y','z'}:
  for n,values in ctx['bone_samples'].items():
   if n.lower()=='root':continue
   value=_transform_data(ctx['component'].get_socket_transform(n,unreal.RelativeTransformSpace.RTS_WORLD));dp,da,ds=_delta(values[index],value)
   stats['bone_samples_checked']+=1;stats['max_bone_position_error_cm']=max(stats['max_bone_position_error_cm'],dp);stats['max_bone_rotation_error_degrees']=max(stats['max_bone_rotation_error_degrees'],da)
   _require(dp<=ctx['position_tolerance'] and da<=ctx['rotation_tolerance'] and ds<=ctx['scale_tolerance'],('Pose cleanup requires the captured FK pose; return to the saved frame or Save again. Changed joint: ' if d.get('mode')=='Pose' else 'Physical body joint world motion changed: ')+n+' at tick '+str(d['ticks'][index]))

def _finish_apply(ctx):
 _assert_apply_scope(ctx,_snapshot(ctx['sequence']));d=ctx['data'];excluded=ctx.get('excluded_reference_bones',['root'])
 full=bool(ctx['verification']['bone_samples_checked']);bone_count=sum(n.lower() not in set(excluded) for n in ctx['bone_samples']) if full else 0
 axes={'translation':list(d['translation_axes']),'rotation':list(d['rotation_axes'])}
 scope='all_body_joints_and_supported_controls' if full else 'selected_world_axes'
 detail=(str(bone_count)+' body joints and supported control channels') if full else ('selected world axes only (T: '+(', '.join(a.upper() for a in axes['translation']) or 'none')+'; R: '+(', '.join(a.upper() for a in axes['rotation']) or 'none')+')')
 message=('Parents zeroed. ' if d.get('zero_parents') else '')+'World motion verified for '+detail+'. Save the animation sequence when ready.'
 return {'cache_asset':_path(ctx['cache']),'controls':d['controls'],'zero_parents':d.get('zero_parents',[]),'parents_zeroed':bool(d.get('zero_parents')),'parent_scales_unchanged':True,'full_body_verified':full,'verified_body_joint_count':bone_count,'verified_world_axes':axes,'verification_scope':scope,'destination_section':_path(ctx['section']),'verification':ctx['verification'],'excluded_reference_bones':excluded,'source_sequence_saved':False,'helpers_retained':True,'message':message}
def _restore_outside_tangents(ctx):
 # Native Control Rig keying can wind surrounding Euler keys and recalculate
 # their tangents. Restore the exact authored keys beyond the bake range.
 lo,hi=ctx['data']['ticks'][0],ctx.get('guard_tick',ctx['data']['ticks'][-1])
 for old in ctx['before']['channels'].values():
  name=old['record']['name'];control=name.split('.')[0]
  allowed=old['section']==ctx['section'] and (control in ctx['data']['controls'] or any(_parent_axis(name,n) for n in ctx['data'].get('zero_parents',[])))
  if not allowed:continue
  channel=old['object'];outside=[]
  now={}
  for key in channel.get_keys():
   time=key.get_time(time_unit=TICKS)
   now[(int(time.frame_number.value),float(time.sub_frame))]=key
  for record in old['record']['keys']:
   time=tuple(record['time'])
   if lo<=sum(time)<=hi:continue
   key=now.get(time)
   if key is None:key=channel.add_key(unreal.FrameNumber(time[0]),record['value'],sub_frame=time[1],time_unit=TICKS)
   elif key.get_value()!=record['value']:key.set_value(record['value'])
   outside.append((key,record))
  for key,record in outside:
   for attr,value in record['attrs'].items():
    if getattr(key,'get_'+attr)()!=value:getattr(key,'set_'+attr)(value)


def _capabilities(kind):
 transform='transform' in kind
 return (transform or 'position' in kind,transform or 'rotator' in kind,(transform and 'noscale' not in kind) or (not transform and 'scale' in kind))

_VERIFY_V2=_verify_sample

def _verify_sample(ctx,index):
 # Rotator-only IK orientation controls have no writable translation; their
 # gizmo locations can move naturally with parents. Position-only PV controls
 # similarly have no independent rotation. All actual skin joints still pass
 # the full world TRS test below when all axes are enabled.
 d=ctx['data'];actual=_read_world(ctx['rig'],ctx['component'],d['controls']);stats=ctx['verification']
 for n,value in actual.items():
  expected=ctx['desired_world_samples'][n][index];raw=_delta(expected,value);caps=_capabilities(_kind(ctx['rig'],n));dp,da,ds=[v if enabled else 0. for v,enabled in zip(raw,caps)]
  stats['max_position_error_cm']=max(stats['max_position_error_cm'],dp);stats['max_rotation_error_degrees']=max(stats['max_rotation_error_degrees'],da);stats['max_scale_error']=max(stats['max_scale_error'],ds);stats['samples_checked']+=1
  _require(dp<=ctx['position_tolerance'] and da<=ctx['rotation_tolerance'] and ds<=ctx['scale_tolerance'],'Supported world channels mismatch for %s at tick %d (%.6f cm, %.6f degrees, %.6f scale).'%(n,d['ticks'][index],dp,da,ds))
 for n in d.get('zero_parents',[]):
  value=_local_value_data(ctx['rig'],n);stats['parents_zero_samples_checked']+=1
  _require(max(abs(v) for v in value[:6])<.0001,'Parent local CONTROL VALUE is not zero: '+n)
  _require(max(abs(a-b) for a,b in zip(value[6:9],ctx['parent_scales'][n][index]))<=ctx['scale_tolerance'],'Parent scale changed: '+n)
 if set(d['translation_axes'])=={'x','y','z'} and set(d['rotation_axes'])=={'x','y','z'}:
  for n,values in ctx['bone_samples'].items():
   if n.lower() in set(ctx.get('excluded_reference_bones',['root'])):continue
   value=_transform_data(ctx['component'].get_socket_transform(n,unreal.RelativeTransformSpace.RTS_WORLD));dp,da,ds=_delta(values[index],value)
   stats['bone_samples_checked']+=1;stats['max_bone_position_error_cm']=max(stats['max_bone_position_error_cm'],dp);stats['max_bone_rotation_error_degrees']=max(stats['max_bone_rotation_error_degrees'],da)
   _require(dp<=ctx['bone_position_tolerance'] and da<=ctx['bone_rotation_tolerance'] and ds<=ctx['scale_tolerance'],('Pose cleanup requires the captured FK pose; return to the saved frame or Save again. Changed joint: ' if d.get('mode')=='Pose' else 'Physical body joint world motion changed: ')+('%s at tick %d (%.6f cm, %.6f degrees, %.6f scale).'%(n,d['ticks'][index],dp,da,ds)))


def select_controls(cache_asset,rig=None):
 asset,d=_load_cache(cache_asset);seq=_focused();_require(_path(seq)==d['sequence'],'Focus the Saved animation sequence first.')
 rig,_,_=_resolve_rig(seq,rig,d['binding_guid']);rig.clear_control_selection()
 for n in d['controls']:rig.select_control(n)
 return {'controls':list(d['controls']),'count':len(d['controls']),'message':'Selected Saved motion controls.'}

def select_locs(cache_asset):
 asset,d=_load_cache(cache_asset);seq=_focused();_require(_path(seq)==d['sequence'],'Focus the Saved animation sequence first.')
 _require(not seq.is_read_only(),'Cannot attach helpers to a read-only sequence.')
 _attach_cache(seq,asset,d);ratio=_rate(seq.get_tick_resolution())/_rate(seq.get_display_rate());lo,hi=_round(d['start_frame']*ratio),_round(d['end_frame']*ratio)
 if not lo<=sum(_get_tick())<=hi:_set_tick(d['ticks'][0])
 _ed().force_update();actors=[];root=_ed().get_current_level_sequence() or seq
 for b in asset.get_bindings():
  try:
   bid=unreal.MovieSceneSequenceExtensions.get_portable_binding_id(root,seq,b)
   actors += [o for o in _ed().get_bound_objects(bid) if isinstance(o,unreal.Actor)]
  except Exception:pass
 if len(actors)!=len(d['controls']):
  tag='QW_WSM_CACHE_'+str(d.get('capture_id',''))
  actors=[a for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors() if tag in [str(t) for t in a.tags]]
 actors=list(dict.fromkeys(actors));_require(len(actors)==len(d['controls']),'Helpers have not spawned in the source sequence yet. Wait a frame and choose Select Locs again.')
 unreal.get_editor_subsystem(unreal.EditorActorSubsystem).set_selected_level_actors(actors)
 _require(_ed().get_focused_level_sequence()==seq,'Source focus unexpectedly changed.')
 return {'count':len(actors),'actors':[_path(a) for a in actors],'message':'Selected Saved helper locators; animation sequence remains focused.'}

def delete_capture(cache_asset):
 _require(_ACTIVE is None,'Wait for the active bake to finish or Cancel first.')
 asset,d=_load_cache(cache_asset);seq=_focused();_require(_path(seq)==d['sequence'],'Focus the Saved animation sequence first.')
 _require(not seq.is_read_only(),'Cannot remove helper attachment from a read-only sequence.')
 attachments=_own_attachments(seq,asset)
 with unreal.ScopedEditorTransaction('Delete world motion helper attachment'):
  seq.modify()
  for track,section in attachments:track.modify();section.modify();track.remove_section(section)
 _ed().force_update()
 return {'removed_attachments':len(attachments),'cache_asset':_path(asset),'cache_retained':True,'source_animation_unchanged':True,'message':'Removed helper attachment. Saved capture remains available; Undo restores the attachment.'}


def apply_sync(cache_asset,rig=None,destination_section=None,position_tolerance_cm=None,rotation_tolerance_degrees=None,scale_tolerance=.0001,evaluator=None,**options):
 ctx=_apply_context(cache_asset,rig,destination_section,position_tolerance_cm,rotation_tolerance_degrees,scale_tolerance,**options);ctx['evaluator']=evaluator
 try:
  if ctx['layer_sections']:return _run_layered_apply(ctx)
  for i,tick in enumerate(ctx['data']['ticks']):_evaluate(tick,evaluator);_sample_component(ctx,i)
  _write_apply(ctx)
  for i,tick in enumerate(ctx['data']['ticks']):_evaluate(tick,evaluator);_verify_sample(ctx,i)
  return _finish_apply(ctx)
 except Exception:
  if ctx['applied']:_restore_snapshot(ctx['before']);ctx['applied']=False
  raise
 finally:
  if _ed().get_focused_level_sequence()==ctx['sequence']:_evaluate(ctx['original_tick'],evaluator)
def _restore_channel_defaults(before):
 # Native Control Rig keying can update defaults while compensating parents.
 # Dense bake keys are the intended edit; defaults remain original verbatim.
 for value in before['channels'].values():
  ch,row=value['object'],value['record'];has=bool(ch.has_default()) if hasattr(ch,'has_default') else False
  if row['has_default']:
   current=ch.get_default() if has else None
   if not has or current!=row['default']:ch.set_default(row['default'])
  elif has and hasattr(ch,'remove_default'):ch.remove_default()
def list_caches(sequence=None):
 seq=sequence or _focused();paths=set()
 # Enumerate saved caches only. Loading unrelated animation assets can hold
 # package file handles and interfere with another editor saving those shots.
 # Source-owned attachment references cover custom capture destinations.
 if unreal.EditorAssetLibrary.does_directory_exist(CACHE_ROOT):
  paths.update(unreal.EditorAssetLibrary.list_assets(CACHE_ROOT,recursive=True,include_folder=False))
 for track in seq.get_tracks():
  for section in track.get_sections():
   if hasattr(section,'get_sequence'):
    path=unreal.EditorAssetLibrary.get_metadata_tag(section,ATTACHMENT_TAG)
    if path:paths.add(str(path))
 result=[]
 for path in sorted(paths):
  try:
   row=inspect_cache(path)
   if row['sequence']==_path(seq):result.append(row)
  except Exception:pass
 return result