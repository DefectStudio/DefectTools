import assert from 'node:assert/strict';
import { randomUUID } from 'node:crypto';
import { mkdir, readFile, readdir } from 'node:fs/promises';
import { createRequire } from 'node:module';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const cache = resolve(process.env.DEFECT_FARM_TEST_CACHE ?? 'E:/AICache/RenderFarm-GroupRerender-Tests/backend');
const runtime = process.env.DEFECT_FARM_TEST_RUNTIME;
const require = createRequire(runtime ? resolve(runtime,'package.json') : import.meta.url);
const { build } = require('esbuild');
const { Miniflare, convertV4MiniflareOptions } = require('miniflare');
const sourceRoot = resolve(dirname(fileURLToPath(import.meta.url)),'..');
await mkdir(cache,{recursive:true});
process.chdir(cache);
const scriptPath = resolve(cache,'dispatcher.mjs');
await build({entryPoints:[resolve(sourceRoot,'src/index.ts')],bundle:true,format:'esm',platform:'neutral',outfile:scriptPath});
const tokens={manager:'test-manager',worker:'test-worker',submit:'test-submit',viewer:'test-viewer'};
const options={modules:true,scriptPath,compatibilityDate:'2026-08-18',d1Databases:['DB'],d1Persist:resolve(cache,`d1-${randomUUID()}`),
  bindings:{ENVIRONMENT:'v2-local',API_VERSION:'v1',LEASE_SECONDS:'300',MANAGER_TOKEN:tokens.manager,
    WORKER_TOKEN:tokens.worker,SUBMIT_TOKEN:tokens.submit,VIEWER_TOKEN:tokens.viewer}};
const farm=new Miniflare(convertV4MiniflareOptions?convertV4MiniflareOptions(options):options);
let assertions=0;
function equal(actual,expected,message){assert.deepEqual(actual,expected,message);assertions++;}
async function request(path,{method='GET',body,expected=200,role='manager'}={}){
  const response=await farm.dispatchFetch(`https://farm.test${path}`,{method,
    headers:{Authorization:`Bearer ${tokens[role]}`,'Content-Type':'application/json'},
    body:body===undefined?undefined:JSON.stringify(body)});
  const data=await response.json();
  equal(Array.isArray(expected)?expected.includes(response.status):response.status,Array.isArray(expected)?true:expected,
    `${method} ${path}: ${JSON.stringify(data)}`);
  return {status:response.status,data};
}
function job(id,shot=id,version=1){
  const stem=`${shot}_beauty_v${String(version).padStart(3,'0')}`;
  const format=`${stem}/${stem}.{frame_number}`;
  return {schema_version:1,publisher_schema_version:4,job_id:id,project:'test-show',job_type:'unreal_movie_render_graph',
    shot_name:shot,render_version:version,priority:50,submitted_utc:'2026-12-08T00:00:00Z',sync_policy:'latest',
    uproject:'C:/Fake/Fake.uproject',level:'/Game/Map_v001.Map_v001',sequence:`/Game/${shot}.${shot}`,
    render_config:'/Game/MRG_beauty.MRG_beauty',frame_start:1001,frame_end:1101,frame_count:100,
    output_directory:'E:/Fake/Output',output_relative_directory:`sequences/${shot}/_output`,
    output_file_name_format:format,mp4_file_name_format:stem,outputs:{exr:true,mp4:true,hero:true},
    overwrite_existing_exr:true,overwrite_existing_mp4:true,
    graph_variable_overrides:{FileNameFormat:{name:'FileNameFormat',enabled:true,value:format,serialized_value:format},
      MP4FileNameFormat:{name:'MP4FileNameFormat',enabled:true,value:stem,serialized_value:stem},
      Hero:{name:'Hero',enabled:true,value:true,serialized_value:'True'}},
    mrq_snapshot:{variables:[{name:'FileNameFormat',value:format,serialized_value:format},{name:'MP4FileNameFormat',value:stem,serialized_value:stem}]},
    submission_fingerprint:`fingerprint-${id}`};
}
let db;
async function seed(id,groupId=`group-${id}`){
  await request('/api/v1/jobs',{method:'POST',body:job(id),expected:201});
  await db.prepare("UPDATE jobs SET status='complete',progress=100,result_json='{\"success\":true}' WHERE id=?1").bind(id).run();
  if(groupId) await request('/api/v1/job-groups',{method:'POST',body:{group_id:groupId,name:groupId,job_ids:[id]},expected:201});
  return (await request(`/api/v1/jobs/${id}`)).data.job;
}
function action(source,id,groupId,version=(source.render_version+1),requestId=randomUUID()){
  return {request_id:requestId,expected_revision:source.revision,job:job(id,source.shot_name,version),replace_source_group_id:groupId};
}
const replace=(sourceId,body,expected=201,role='manager')=>request(`/api/v1/jobs/${sourceId}/rerender-in-group`,{method:'POST',body,expected,role});
async function group(id){return (await request('/api/v1/job-groups')).data.groups.find(g=>g.group_id===id);}
async function rowCount(table,id){return (await db.prepare(`SELECT COUNT(*) AS count FROM ${table} WHERE job_id=?1`).bind(id).first()).count;}
try{
  db=await farm.getD1Database('DB');
  for(const migration of (await readdir(resolve(sourceRoot,'migrations'))).filter(n=>n.endsWith('.sql')).sort()){
    const sql=await readFile(resolve(sourceRoot,'migrations',migration),'utf8');
    for(const statement of sql.split(/;\s*(?:\r?\n|$)/).map(s=>s.trim()).filter(Boolean)) await db.prepare(statement).run();
  }
  equal((await request('/health')).data.features.group_rerender_replace,true);
  const source=await seed('source','source-group');
  await db.prepare("INSERT INTO job_blacklist (job_id,worker_id,created_at) VALUES ('source','OLD','2026-12-08')").run();
  await db.prepare("INSERT INTO job_events (job_id,event_type,created_at) VALUES ('source','test-history','2026-12-08')").run();
  const beforeGroup=await group('source-group');
  const body=action(source,'child-2','source-group');
  const first=(await replace('source',body)).data;
  equal(first.source_deleted,true);equal(first.group_id,'source-group');equal(first.group_member,true);
  equal(first.job.status,'queued');equal(first.job.attempt,0);equal(first.job.worker,null);
  equal(first.job.level,source.level);equal(first.job.render_config,source.render_config);
  equal(first.job.graph_variable_overrides.Hero,source.graph_variable_overrides.Hero);
  equal(first.job.graph_variable_overrides.MP4FileNameFormat.serialized_value,'source_beauty_v002');
  await request('/api/v1/jobs/source',{expected:404});
  equal(await rowCount('job_blacklist','source'),0);equal(await rowCount('job_events','source'),0);
  const afterGroup=await group('source-group');
  equal(afterGroup.job_ids,['child-2']);equal(afterGroup.revision,beforeGroup.revision+1);
  equal((await request('/api/v1/jobs')).data.jobs.length,1);
  await db.prepare("UPDATE jobs SET status='rendering',attempt_count=1,worker_id='ACTIVE-WORKER',lease_token='active-lease',lease_expires_at=unixepoch()+300,progress=31 WHERE id='child-2'").run();
  const claimed=(await request('/api/v1/jobs/child-2')).data.job;
  const replay=(await replace('source',body,200)).data;
  equal(replay.created,false);equal(replay.source_deleted,true);equal(replay.job,claimed);
  equal((await group('source-group')).revision,afterGroup.revision,'Replay never bumps group revision');
  equal((await replace('source',{...body,replace_source_group_id:'wrong-group'},409)).data.error.code,'request_id_conflict');
  const normalBody={...body};delete normalBody.replace_source_group_id;
  equal((await request('/api/v1/jobs/source/rerender',{method:'POST',body:normalBody,expected:409})).data.error.code,'request_id_conflict');
  await request('/api/v1/jobs/source/rerender',{method:'POST',body,expected:400});
  await request('/api/v1/job-groups',{method:'POST',body:{group_id:'moved-group',name:'Moved',job_ids:['child-2']},expected:201});
  const movedRevision=(await group('moved-group')).revision;
  const movedReplay=(await replace('source',body,200)).data;
  equal(movedReplay.group_member,false);equal((await group('moved-group')).job_ids,['child-2']);
  equal((await group('moved-group')).revision,movedRevision,'Replay does not reclaim a moved child');

  const conflictSource=await seed('conflict-source');
  const conflictBody=action(conflictSource,'conflict-child','group-conflict-source');
  await request('/api/v1/jobs',{method:'POST',body:job('reserved-2','conflict-source',2),expected:201});
  const collision=(await replace('conflict-source',conflictBody,409)).data;
  equal(collision.error.code,'render_version_conflict');equal(collision.error.details.next_render_version,3);
  equal((await group('group-conflict-source')).job_ids,['conflict-source']);
  equal((await request('/api/v1/jobs/conflict-source')).data.job.status,'complete');
  const higher=(await replace('conflict-source',{...conflictBody,job:job('conflict-child-3','conflict-source',3)})).data;
  equal(higher.job.render_version,3);equal((await group('group-conflict-source')).job_ids,['conflict-child-3']);

  const wrong=await seed('wrong-membership');
  await replace(wrong.job_id,action(wrong,'must-not-exist','moved-group'),409);
  await request('/api/v1/jobs/must-not-exist',{expected:404});
  equal((await group('group-wrong-membership')).job_ids,[wrong.job_id]);

  const rollback=await seed('rollback-source');
  const rollbackBefore=await group('group-rollback-source');
  const rollbackBody=action(rollback,'rollback-child','group-rollback-source');
  await db.prepare("CREATE TRIGGER fail_replacement BEFORE DELETE ON jobs WHEN OLD.id='rollback-source' BEGIN SELECT RAISE(ABORT,'Deliberate replacement failure'); END").run();
  await replace('rollback-source',rollbackBody,500);
  await request('/api/v1/jobs/rollback-child',{expected:404});
  equal((await request('/api/v1/jobs/rollback-source')).data.job.status,'complete');
  equal(await group('group-rollback-source'),rollbackBefore,'Failure rolls back membership and revision');
  await db.prepare('DROP TRIGGER fail_replacement').run();
  await db.prepare("CREATE TRIGGER ignore_replacement BEFORE DELETE ON jobs WHEN OLD.id='rollback-source' BEGIN SELECT RAISE(IGNORE); END").run();
  await replace('rollback-source',rollbackBody,500);
  await request('/api/v1/jobs/rollback-child',{expected:404});
  equal(await group('group-rollback-source'),rollbackBefore,'An ignored delete also rolls back the entire swap');
  await db.prepare('DROP TRIGGER ignore_replacement').run();
  await replace('rollback-source',rollbackBody);

  const race=await seed('race-source');
  const raceBodies=[action(race,'race-child-a','group-race-source'),action(race,'race-child-b','group-race-source')];
  const raceResults=await Promise.all(raceBodies.map(body=>replace('race-source',body,[201,404,409])));
  equal(raceResults.filter(result=>result.status===201).length,1);
  const winner=raceResults.find(result=>result.status===201).data.job.job_id;
  equal((await group('group-race-source')).job_ids,[winner]);
  equal((await group('group-race-source')).revision,2);
  await request('/api/v1/jobs/race-source',{expected:404});
  for(const candidate of raceBodies) await request(`/api/v1/jobs/${candidate.job.job_id}`,{expected:candidate.job.job_id===winner?200:404});

  const dissolve=await seed('dissolve-source');
  const folder=await group('group-dissolve-source');
  const [replaceRace,deleteRace]=await Promise.all([
    replace(dissolve.job_id,action(dissolve,'dissolve-child','group-dissolve-source'),[201,409]),
    request('/api/v1/job-groups/group-dissolve-source',{method:'DELETE',body:{expected_revision:folder.revision},expected:[200,409]}),
  ]);
  equal(Number(replaceRace.status===201)+Number(deleteRace.status===200),1,'Exactly one conflicting folder operation wins');
  if(replaceRace.status===201){equal((await group(folder.group_id)).job_ids,['dissolve-child']);await request(`/api/v1/jobs/${dissolve.job_id}`,{expected:404});}
  else{equal(await group(folder.group_id),undefined);await request('/api/v1/jobs/dissolve-child',{expected:404});equal((await request(`/api/v1/jobs/${dissolve.job_id}`)).data.job.status,'complete');}

  const regroup=await seed('regroup-source');
  const [replaceRegroup,moveRegroup]=await Promise.all([
    replace(regroup.job_id,action(regroup,'regroup-child','group-regroup-source'),[201,409]),
    request('/api/v1/job-groups',{method:'POST',body:{group_id:'concurrent-new-folder',name:'New folder',job_ids:[regroup.job_id]},expected:[201,409]}),
  ]);
  equal(Number(replaceRegroup.status===201)+Number(moveRegroup.status===201),1,'Regroup and replace cannot both claim the source');
  if(replaceRegroup.status===201){equal((await group('group-regroup-source')).job_ids,['regroup-child']);equal(await group('concurrent-new-folder'),undefined);}
  else{equal((await group('concurrent-new-folder')).job_ids,[regroup.job_id]);equal((await request(`/api/v1/jobs/${regroup.job_id}`)).data.job.status,'complete');await request('/api/v1/jobs/regroup-child',{expected:404});}

  const stale=await seed('stale-source');
  const staleBody=action(stale,'stale-child','group-stale-source');
  await replace(stale.job_id,{...staleBody,expected_revision:stale.revision+1},409);
  await request('/api/v1/jobs/stale-child',{expected:404});
  equal((await group('group-stale-source')).job_ids,[stale.job_id]);
  await db.prepare("UPDATE jobs SET status='queued' WHERE id='stale-source'").run();
  await replace(stale.job_id,staleBody,409);
  equal((await request('/api/v1/jobs/stale-source')).data.job.status,'queued');
  await request('/api/v1/jobs/stale-child',{expected:404});

  const unauthorized=await seed('unauthorized-source');
  for(const role of ['worker','submit','viewer']) await replace(unauthorized.job_id,action(unauthorized,`no-${role}`,'group-unauthorized-source'),403,role);
  await replace(unauthorized.job_id,{request_id:randomUUID(),expected_revision:0,job:job('missing-group')},400);
  await replace(unauthorized.job_id,action(unauthorized,'stale','group-unauthorized-source',2),201);
  const plain=await seed('plain-source');
  const plainBody=action(plain,'plain-child','group-plain-source');delete plainBody.replace_source_group_id;
  const plainResult=(await request('/api/v1/jobs/plain-source/rerender',{method:'POST',body:plainBody,expected:201})).data;
  equal(plainResult.source_deleted,false);equal(plainResult.group_id,null);
  equal((await group('group-plain-source')).job_ids,['plain-source'],'Single rerender keeps original behavior');
  equal((await request('/api/v1/jobs/plain-source')).data.job.status,'complete');
  console.log(JSON.stringify({ok:true,assertions,cache}));
}finally{await farm.dispose();}
