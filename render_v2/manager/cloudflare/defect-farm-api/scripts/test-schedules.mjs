import assert from 'node:assert/strict';
import { randomUUID } from 'node:crypto';
import { mkdir, readFile, readdir } from 'node:fs/promises';
import { createRequire } from 'node:module';
import { dirname, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const cache=resolve(process.env.DEFECT_FARM_TEST_CACHE??'E:/AICache/RenderFarm-Scheduling-Tests/backend');
const runtime=process.env.DEFECT_FARM_TEST_RUNTIME;
const require=createRequire(runtime?resolve(runtime,'package.json'):import.meta.url);
const {build}=require('esbuild');const {Miniflare,convertV4MiniflareOptions}=require('miniflare');
const sourceRoot=resolve(dirname(fileURLToPath(import.meta.url)),'..');
await mkdir(cache,{recursive:true});process.chdir(cache);
await build({entryPoints:[resolve(sourceRoot,'src/index.ts')],bundle:true,format:'esm',platform:'neutral',outfile:resolve(cache,'dispatcher.mjs')});
await build({entryPoints:[resolve(sourceRoot,'src/schedules.ts')],bundle:true,format:'esm',platform:'neutral',outfile:resolve(cache,'schedule-math.mjs')});
const {nextPacificOccurrence,latestPacificOccurrence,pacificDate,pacificOffsetMinutes,normalizePacificSchedules,tickGroupSchedules}=await import(pathToFileURL(resolve(cache,'schedule-math.mjs')).href);
const tokens={manager:'test-manager',worker:'test-worker',submit:'test-submit',viewer:'test-viewer'};
const options={modules:true,scriptPath:resolve(cache,'dispatcher.mjs'),compatibilityDate:'2026-08-18',d1Databases:['DB'],d1Persist:resolve(cache,`d1-${randomUUID()}`),
  bindings:{ENVIRONMENT:'v2-local',API_VERSION:'v1',LEASE_SECONDS:'300',MANAGER_TOKEN:tokens.manager,WORKER_TOKEN:tokens.worker,SUBMIT_TOKEN:tokens.submit,VIEWER_TOKEN:tokens.viewer}};
const farm=new Miniflare(convertV4MiniflareOptions?convertV4MiniflareOptions(options):options);
let assertions=0,db;
function equal(actual,expected,message){assert.deepEqual(actual,expected,message);assertions++;}
async function request(path,{method='GET',body,expected=200,role='manager'}={}){
  const response=await farm.dispatchFetch(`https://farm.test/api/v1${path}`,{method,headers:{Authorization:`Bearer ${tokens[role]}`,'Content-Type':'application/json'},body:body===undefined?undefined:JSON.stringify(body)});
  const data=await response.json();equal(response.status,expected,`${method} ${path}: ${JSON.stringify(data)}`);return data;
}
function job(id,shot=id,version=1){
  const stem=`${shot}_beauty_v${String(version).padStart(3,'0')}`,format=`${stem}/${stem}.{frame_number}`;
  return {schema_version:1,publisher_schema_version:4,job_id:id,project:'test-show',job_type:'unreal_movie_render_graph',shot_name:shot,render_version:version,priority:50,
    submitted_utc:'2026-12-08T00:00:00Z',sync_policy:'latest',uproject:'C:/Fake/Fake.uproject',level:'/Game/Map.Map',sequence:`/Game/${shot}.${shot}`,
    render_config:'/Game/MRG.MRG',frame_start:1001,frame_end:1101,frame_count:100,output_directory:'E:/Fake/Output',output_relative_directory:`sequences/${shot}/_output`,
    output_file_name_format:format,mp4_file_name_format:stem,outputs:{exr:true,mp4:true,hero:true},overwrite_existing_exr:true,overwrite_existing_mp4:true,
    graph_variable_overrides:{FileNameFormat:{enabled:true,value:format,serialized_value:format},MP4FileNameFormat:{enabled:true,value:stem,serialized_value:stem}},
    submission_fingerprint:`fingerprint-${id}`};
}
async function seed(name,count=1){
  const ids=[];for(let i=0;i<count;i++){const id=`${name}-${i}`;ids.push(id);await request('/jobs',{method:'POST',body:job(id),expected:201});await db.prepare("UPDATE jobs SET status='complete',render_finished_at='2026-12-08T01:00:00.000Z' WHERE id=?1").bind(id).run();}
  await request('/job-groups',{method:'POST',body:{group_id:name,name,job_ids:ids},expected:201});
  const schedule=(await request('/group-schedules',{method:'POST',body:{group_id:name},expected:201})).schedule;return {schedule,ids};
}
async function enable(schedule){return (await request(`/group-schedules/${schedule.schedule_id}`,{method:'PUT',body:{expected_revision:schedule.revision,time:'22:30',weekdays:[0,1,2,3,4,5,6],enabled:true}})).schedule;}
async function due(schedule,minutes=1){const stamp=new Date(Date.now()-minutes*60000);const local=new Date(stamp.getTime()+pacificOffsetMinutes(stamp)*60000).toISOString();await db.prepare('UPDATE group_schedules SET next_run_at=?1,time_pst=?2 WHERE id=?3').bind(stamp.toISOString(),local.slice(11,16),schedule.schedule_id).run();}
async function claim(worker='W',projects=['test-show']){return request('/schedule-runs/claim',{method:'POST',role:'worker',body:{worker_id:worker,projects}});}
const auth=run=>({worker_id:run.worker_id??'W',lease_token:run.lease_token});
async function plan(run,source){const original=(await request(`/jobs/${source.source_job_id}`)).job;return {schema_version:1,source_job_id:source.source_job_id,source_revision:source.source_revision,request_id:source.request_id,source_job_name:source.source_job_id,next_version:2,source_data:original,stem_prefix:`${original.shot_name}_beauty`,output_relative_directory:original.output_relative_directory};}
async function save(run,source,saved){return request(`/schedule-runs/${run.run_id}/plans`,{method:'POST',role:'worker',body:{...auth(run),source_job_id:source.source_job_id,plan:saved??await plan(run,source)}});}
function rerender(run,source,id){return {...auth(run),request_id:source.request_id,expected_revision:source.source_revision,replace_source_group_id:run.group_id,job:job(id,source.source_job_id,2)};}
const replace=(run,source,body,expected=201)=>request(`/schedule-runs/${run.run_id}/jobs/${source.source_job_id}/rerender`,{method:'POST',role:'worker',body,expected});
async function history(schedule){return (await request(`/group-schedules/${schedule.schedule_id}/runs`)).runs;}
try{
  db=await farm.getD1Database('DB');for(const name of (await readdir(resolve(sourceRoot,'migrations'))).filter(n=>n.endsWith('.sql')).sort()){
    const sql=await readFile(resolve(sourceRoot,'migrations',name),'utf8');for(const statement of sql.split(/;\s*(?:\r?\n|$)/).map(s=>s.trim()).filter(Boolean))await db.prepare(statement).run();
  }
  const everyDay=[0,1,2,3,4,5,6];
  equal(nextPacificOccurrence('22:00',everyDay,new Date('2026-07-01T01:00:00Z')),'2026-07-01T05:00:00.000Z','Summer follows PDT UTC-7');
  equal(nextPacificOccurrence('22:00',everyDay,new Date('2026-12-01T01:00:00Z')),'2026-12-01T06:00:00.000Z','Winter follows PST UTC-8');
  equal(nextPacificOccurrence('22:00',[0],new Date('2026-12-08T06:00:00Z')),'2026-12-15T06:00:00.000Z','Monday maps to0 and exact instant advances');
  equal(nextPacificOccurrence('01:30',[6],new Date('2026-11-01T08:00:00Z')),'2026-11-01T08:30:00.000Z','Repeated fall hour chooses earlier PDT occurrence');
  equal(nextPacificOccurrence('01:30',[6],new Date('2026-11-01T08:31:00Z')),'2026-11-08T09:30:00.000Z','Fall hour cannot create a second occurrence');
  equal(latestPacificOccurrence('01:30',[6],new Date('2026-11-01T09:15:00Z')),'2026-11-01T08:30:00.000Z','Fall catch-up retains earlier occurrence after clock repeats');
  equal(nextPacificOccurrence('02:30',[6],new Date('2026-03-08T09:00:00Z')),'2026-03-08T10:30:00.000Z','Missing spring 02:30 shifts forward to03:30');
  equal(nextPacificOccurrence('02:30',everyDay,new Date('2026-03-08T10:30:00Z')),'2026-03-09T09:30:00.000Z','Following day returns to02:30 local time');
  equal(latestPacificOccurrence('02:30',everyDay,new Date('2026-03-08T10:29:00Z')),'2026-03-07T10:30:00.000Z','Gap occurrence is not due before shifted instant');
  equal(latestPacificOccurrence('02:30',everyDay,new Date('2026-03-08T10:30:00Z')),'2026-03-08T10:30:00.000Z','Gap occurrence due exactly once at shifted instant');
  equal(pacificDate(new Date('2026-07-01T06:59:59Z')),'2026-06-30','Summer UTC date can differ from Pacific date');
  equal(pacificDate(new Date('2026-07-01T07:00:00Z')),'2026-07-01','Midnight uses hour00 on its proper date');
  equal(pacificDate(new Date('2027-01-01T07:59:59Z')),'2026-12-31','Pacific year boundary');
  equal(nextPacificOccurrence('00:00',[2],new Date('2026-07-01T06:59:59Z')),'2026-07-01T07:00:00.000Z','Weekdays use local date, not UTC');
  equal(pacificOffsetMinutes(new Date('2026-03-08T09:59:59.999Z')),-480);
  equal(pacificOffsetMinutes(new Date('2026-03-08T10:00:00Z')),-420);
  equal(pacificOffsetMinutes(new Date('2026-11-01T08:59:59.999Z')),-420);
  equal(pacificOffsetMinutes(new Date('2026-11-01T09:00:00Z')),-480);
  const migration=await seed('timezone-migration');let migrated=await enable(migration.schedule);
  await db.prepare("UPDATE group_schedules SET timezone='PST',next_run_at='2026-07-01T06:30:00.000Z' WHERE id=?1").bind(migrated.schedule_id).run();
  await db.prepare("INSERT INTO schedule_runs(id,schedule_id,group_id,group_name,local_date,scheduled_for,status,materialization_token,created_at,worker_id,lease_token,lease_expires_at) VALUES('legacy-run',?1,'timezone-migration','Legacy','2026-06-29','2026-06-30T06:30:00.000Z','executing','legacy-token','2026-06-30T06:30:00.000Z','W','keep-this-lease',unixepoch()+300)").bind(migrated.schedule_id).run();
  await Promise.all([normalizePacificSchedules({DB:db},new Date('2026-07-01T01:00:00Z')),normalizePacificSchedules({DB:db},new Date('2026-07-01T01:00:00Z'))]);
  let converted=await db.prepare('SELECT * FROM group_schedules WHERE id=?1').bind(migrated.schedule_id).first();
  equal(converted.timezone,'America/Los_Angeles');equal(converted.next_run_at,'2026-07-01T05:30:00.000Z');equal(converted.revision,migrated.revision+1,'Concurrent migration increments revision only once');
  equal((await db.prepare("SELECT lease_token FROM schedule_runs WHERE id='legacy-run'").first()).lease_token,'keep-this-lease','Migration preserves live occurrence lease and history');
  await normalizePacificSchedules({DB:db},new Date('2026-07-02T01:00:00Z'));converted=await db.prepare('SELECT * FROM group_schedules WHERE id=?1').bind(migrated.schedule_id).first();
  equal(converted.next_run_at,'2026-07-01T05:30:00.000Z','Repeated reads never move an already converted recurrence');equal(converted.revision,migrated.revision+1);
  migrated=(await request('/group-schedules')).schedules.find(s=>s.schedule_id===migrated.schedule_id);equal(migrated.utc_offset_minutes,-420,'DTO offset describes next occurrence');
  await request(`/group-schedules/${migrated.schedule_id}`,{method:'PUT',body:{expected_revision:migrated.revision,enabled:false}});
  const fold=await seed('fall-fold');await enable(fold.schedule);await db.prepare("UPDATE group_schedules SET next_run_at='2026-11-01T08:30:00.000Z',time_pst='01:30' WHERE id=?1").bind(fold.schedule.schedule_id).run();
  await tickGroupSchedules({DB:db},new Date('2026-11-01T08:31:00Z'));await tickGroupSchedules({DB:db},new Date('2026-11-01T09:31:00Z'));
  const foldRows=(await db.prepare('SELECT * FROM schedule_runs WHERE schedule_id=?1').bind(fold.schedule.schedule_id).all()).results;
  equal(foldRows.length,1,'Cron creates one local-date occurrence across both fall hours');equal(foldRows[0].local_date,'2026-11-01');equal(foldRows[0].scheduled_for,'2026-11-01T08:30:00.000Z');
  await db.prepare('UPDATE group_schedules SET enabled=0 WHERE id=?1').bind(fold.schedule.schedule_id).run();
  await request('/group-schedules',{method:'POST',role:'worker',body:{group_id:'none'},expected:403});
  await request('/schedule-runs/claim',{method:'POST',body:{worker_id:'X',projects:['test-show']},expected:403});
  let {schedule,ids}=await seed('nightly',2);equal(schedule.draft,true);equal(schedule.enabled,false);equal(schedule.time,null);equal(schedule.weekdays,[]);
  const duplicate=await request('/group-schedules',{method:'POST',body:{group_id:'nightly'}});equal(duplicate.schedule.schedule_id,schedule.schedule_id);equal(duplicate.created,false);
  equal((await claim()).run_available,false,'Draft cannot execute');
  await request(`/group-schedules/${schedule.schedule_id}`,{method:'PUT',body:{expected_revision:1,time:'24:00',weekdays:[0],enabled:true},expected:400});
  await request(`/group-schedules/${schedule.schedule_id}`,{method:'PUT',body:{expected_revision:1,time:'22:00',weekdays:[],enabled:true},expected:400});
  schedule=await enable(schedule);equal(schedule.utc_offset_minutes,pacificOffsetMinutes(new Date(schedule.next_run_utc)));equal(schedule.timezone,'America/Los_Angeles');equal(schedule.draft,false);equal(schedule.revision,2);
  await request(`/group-schedules/${schedule.schedule_id}`,{method:'PUT',body:{expected_revision:1,enabled:false},expected:409});
  await due(schedule);equal((await claim('OTHER',['another-show'])).run_available,false,'Only worker with every source project can claim');
  const claims=await Promise.all([claim(),claim('W2')]);equal(claims.filter(c=>c.run_available).length,1,'Concurrent claims select one lease');
  let run=claims.find(c=>c.run_available).run;run.worker_id=claims[0].run_available?'W':'W2';equal(run.source_jobs.length,2);equal(run.status,'executing');
  const [first,second]=run.source_jobs;const firstPlan=await plan(run,first);await save(run,first,firstPlan);
  await replace(run,first,rerender(run,first,'child-first'),409);equal((await request(`/jobs/${first.source_job_id}`)).job.status,'complete','No mutation before ALL plans');
  await save(run,second);const body=rerender(run,first,'child-first');const receipt=await replace(run,first,body);equal(receipt.source_deleted,true);equal(receipt.group_id,'nightly');
  await request(`/jobs/${first.source_job_id}`,{expected:404});equal((await replace(run,first,body,200)).job.job_id,'child-first','Lost response replays durable receipt');
  await request(`/schedule-runs/${run.run_id}/finish`,{method:'POST',role:'worker',body:{...auth(run),outcome:'submitted'},expected:409});
  await db.prepare('UPDATE schedule_runs SET lease_expires_at=unixepoch()-1 WHERE id=?1').bind(run.run_id).run();
  await replace(run,second,rerender(run,second,'forbidden-stale'),409);await request('/jobs/forbidden-stale',{expected:404});
  await db.prepare("UPDATE jobs SET status='rendering',worker_id='RENDERING',lease_token='job-lease',lease_expires_at=unixepoch()+300,attempt_count=1 WHERE id='child-first'").run();
  const old=run;run=(await claim('RECOVER')).run;run.worker_id='RECOVER';equal(run.run_id,old.run_id);equal(run.source_jobs[0].plan,firstPlan);equal(run.source_jobs[0].receipt.job.job_id,'child-first');
  equal((await db.prepare("SELECT lease_token FROM jobs WHERE id='child-first'").first()).lease_token,'job-lease','Resuming receipt never resets rendering child lease');
  await request(`/schedule-runs/${run.run_id}/heartbeat`,{method:'POST',role:'worker',body:auth(old),expected:409});
  await replace(run,second,rerender(run,second,'child-second'));await request(`/schedule-runs/${run.run_id}/finish`,{method:'POST',role:'worker',body:{...auth(run),outcome:'submitted',message:'Both submitted'}});
  let runs=await history(schedule);equal(runs[0].status,'rendering');equal(runs[0].submitted_job_count,2);equal(runs[0].rendered_utc,null,'Submission is not completed rendering');
  await db.prepare("UPDATE jobs SET status='rendering' WHERE id='child-first'").run();equal((await history(schedule))[0].status,'rendering');
  await db.prepare("UPDATE jobs SET status='complete',render_finished_at='2026-12-08T23:00:00.000Z' WHERE id IN ('child-first','child-second')").run();
  runs=await history(schedule);equal(runs[0].status,'complete');equal(runs[0].rendered_utc,'2026-12-08T23:00:00.000Z');
  await db.prepare("DELETE FROM jobs WHERE id='child-first'").run();equal((await history(schedule))[0].completed_job_count,2,'Completion survives next-night source deletion');
  const listing=(await request('/group-schedules')).schedules.find(s=>s.schedule_id===schedule.schedule_id);equal(listing.last_rendered_utc,'2026-12-08T23:00:00.000Z');assert.ok(listing.last_submitted_utc);assertions++;
  // An old unstarted occurrence is skipped, never submitted days later.
  const offline=await seed('offline');await enable(offline.schedule);await due(offline.schedule,180);equal((await claim()).run_available,false);equal((await history(offline.schedule))[0].status,'skipped');
  const waiting=await seed('waiting');await enable(waiting.schedule);await due(waiting.schedule);await claim('INCOMPATIBLE',['another-show']);
  await db.prepare("UPDATE schedule_runs SET scheduled_for=?1 WHERE group_id='waiting'").bind(new Date(Date.now()-3*3600000).toISOString()).run();equal((await claim()).run_available,false);equal((await history(waiting.schedule))[0].status,'skipped','Pending expires when workers unavailable');
  // A busy/failed group is skipped without changing any job.
  const busy=await seed('busy');await enable(busy.schedule);await db.prepare("UPDATE jobs SET status='failed' WHERE id=?1").bind(busy.ids[0]).run();await due(busy.schedule);equal((await claim()).run_available,false);equal((await history(busy.schedule))[0].status,'skipped');
  // Pause invalidates executor authorization, including a saved prepared plan.
  const cancel=await seed('cancel');let active=await enable(cancel.schedule);await due(active);const canceled=(await claim()).run;canceled.worker_id='W';await save(canceled,canceled.source_jobs[0]);
  active=(await request(`/group-schedules/${active.schedule_id}`,{method:'PUT',body:{expected_revision:active.revision,enabled:false}})).schedule;
  await replace(canceled,canceled.source_jobs[0],rerender(canceled,canceled.source_jobs[0],'canceled-child'),409);equal((await history(active))[0].status,'canceled');
  await request(`/group-schedules/${active.schedule_id}`,{method:'DELETE',body:{expected_revision:active.revision}});equal((await request('/group-schedules')).schedules.some(s=>s.schedule_id===active.schedule_id),false);
  const restored=(await request('/group-schedules',{method:'POST',body:{group_id:'cancel'},expected:201})).schedule;equal(restored.schedule_id,active.schedule_id);equal(restored.draft,true);equal(restored.time,null);equal(restored.weekdays,[]);
  const outage=await seed('outage');await enable(outage.schedule);await due(outage.schedule);await db.prepare('UPDATE group_schedules SET next_run_at=?1 WHERE id=?2').bind(new Date(Date.now()-3*86400000).toISOString(),outage.schedule.schedule_id).run();
  const catchup=(await claim()).run;catchup.worker_id='W';equal(catchup.group_id,'outage');equal(new Date(catchup.scheduled_for_utc).getTime()>Date.now()-2*3600000,true,'Only latest due occurrence catches up after multi-day outage');
  equal((await history(outage.schedule)).length,1,'No missed-day avalanche');
  await save(catchup,catchup.source_jobs[0]);const beforeDelete=(await request('/group-schedules')).schedules.find(s=>s.group_id==='outage');
  await request(`/group-schedules/${beforeDelete.schedule_id}`,{method:'DELETE',body:{expected_revision:beforeDelete.revision}});
  await replace(catchup,catchup.source_jobs[0],rerender(catchup,catchup.source_jobs[0],'removed-schedule-child'),409);await request('/jobs/removed-schedule-child',{expected:404});
  // Fault injection proves receipt checkpoint and source deletion roll back as
  // one operation, rather than relying only on ordinary HTTP prechecks.
  const fault=await seed('fault');await enable(fault.schedule);await due(fault.schedule);const faulty=(await claim()).run;faulty.worker_id='W';await save(faulty,faulty.source_jobs[0]);
  await db.prepare("CREATE TRIGGER refuse_schedule_receipt BEFORE UPDATE OF receipt_json ON schedule_run_jobs WHEN NEW.run_id=?1 BEGIN SELECT RAISE(IGNORE); END".replace('?1',`'${faulty.run_id}'`)).run();
  await replace(faulty,faulty.source_jobs[0],rerender(faulty,faulty.source_jobs[0],'fault-child'),500);await request('/jobs/fault-child',{expected:404});equal((await request(`/jobs/${fault.ids[0]}`)).job.status,'complete','Receipt failure restores source');
  equal((await db.prepare('SELECT receipt_json FROM schedule_run_jobs WHERE run_id=?1').bind(faulty.run_id).first()).receipt_json,null);
  await db.prepare('DROP TRIGGER refuse_schedule_receipt').run();
  // This trigger simulates a source revision race; no accepted child/source
  // half-swap may survive its failed DELETE assertion.
  await db.prepare(`CREATE TRIGGER change_scheduled_source BEFORE INSERT ON jobs WHEN NEW.id='race-child' BEGIN UPDATE jobs SET revision=revision+1 WHERE id='${fault.ids[0]}'; END`).run();
  await replace(faulty,faulty.source_jobs[0],rerender(faulty,faulty.source_jobs[0],'race-child'),500);await request('/jobs/race-child',{expected:404});equal((await request(`/jobs/${fault.ids[0]}`)).job.revision,faulty.source_jobs[0].source_revision,'Race rolls back source revision too');
  await db.prepare('DROP TRIGGER change_scheduled_source').run();
  await db.prepare(`CREATE TRIGGER revoke_schedule_lease BEFORE INSERT ON jobs WHEN NEW.id='revoked-child' BEGIN UPDATE schedule_runs SET lease_expires_at=unixepoch()-1 WHERE id='${faulty.run_id}'; END`).run();
  await replace(faulty,faulty.source_jobs[0],rerender(faulty,faulty.source_jobs[0],'revoked-child'),500);await request('/jobs/revoked-child',{expected:404});equal((await request(`/jobs/${fault.ids[0]}`)).job.status,'complete','Lease loss at mutation boundary rolls back source deletion and receipt');
  equal((await db.prepare('SELECT receipt_json FROM schedule_run_jobs WHERE run_id=?1').bind(faulty.run_id).first()).receipt_json,null);await db.prepare('DROP TRIGGER revoke_schedule_lease').run();
  await request(`/group-schedules/${restored.schedule_id}/runs`,{role:'viewer'});await request('/group-schedules',{role:'submit',expected:403});
  equal(ids.length,2);
  console.log(JSON.stringify({ok:true,assertions,cache}));
}finally{await farm.dispose();}
