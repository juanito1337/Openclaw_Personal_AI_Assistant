import test from 'node:test';
import assert from 'node:assert/strict';
import { createInvoiceChecks, progressReader } from '../docker/openclaw-personal-assistant-plugin/invoice-check-progress.js';
const connection = () => ({connected:true,account_id:'account', revision:'one', invoice_archive:{configured:true, archive_id:'archive', folder:'Belege'}, access:{binding:{policy_revision:'one'}}});
const tick = () => new Promise(resolve => setImmediate(resolve));

test('progress reader accepts bounded split records and projects only counters', () => {
 const events=[]; const read=progressReader(e=>events.push(e));
 read('private error\nINVOICE_PRO'); read('GRESS {"phase":"registers","completed":1,"total":2,"secret":"hidden"}\n');
 read('INVOICE_PROGRESS {"phase":"registers","completed":9,"total":2}\n');
 read('INVOICE_PROGRESS '+ 'x'.repeat(5000)+'\n');
 read('INVOICE_PROGRESS {"phase":"listing","completed":0,"total":null}\n');
 assert.deepEqual(events,[{phase:'registers',completed:1,total:2},{phase:'listing',completed:0,total:null}]);
});
test('checks expose real progress, deduplicate starts and return completion', async () => {
 let finish, report, calls=0;
 const checks=createInvoiceChecks(async(c,r,onProgress)=>{calls++;report=onProgress;return new Promise(resolve=>finish=resolve);});
 assert.equal(checks.status('actor',connection()).invoice_check.state,'unknown');
 assert.equal(checks.start('actor',connection(),{}).invoice_check.state,'running');
 checks.start('actor',connection(),{}); await tick(); assert.equal(calls,1);
 report('INVOICE_PROGRESS {"phase":"registers","completed":1,"total":2}\n');
 assert.equal(checks.status('actor',connection()).invoice_check.completed,1);
 finish({state:'checked',complete:true,digest:'a'.repeat(64)}); await tick();
 assert.equal(checks.status('actor',connection()).invoice_check.state,'completed');
 assert.equal(checks.status('actor',connection()).invoice_comparison.complete,true);
});
test('changed selection or actor cannot recover a previous result and no poll starts work', async () => {
 let finish,calls=0;
 const checks=createInvoiceChecks(async()=>{calls++;return new Promise(r=>finish=r);});
 checks.start('actor',connection(),{}); await tick();
 assert.equal(checks.status('other',connection()).invoice_check.state,'unknown');
 const changed=connection();changed.revision='two';
 assert.equal(checks.status('actor',changed).invoice_check.state,'unknown');
 finish({state:'checked',complete:true});await tick();
 assert.equal(checks.status('actor',changed).invoice_check.state,'unknown');assert.equal(calls,1);
});
test('partial, failure and expired results never become successful', async () => {
 let now=0;
 const checks=createInvoiceChecks(async()=>({state:'incomplete',complete:false}),{now:()=>now});
 checks.start('actor',connection(),{});await tick();
 assert.equal(checks.status('actor',connection()).invoice_check.state,'incomplete');
 now=301000;assert.equal(checks.status('actor',connection()).invoice_check.state,'unknown');
 const broken=createInvoiceChecks(async()=>{throw new Error('private');});
 broken.start('actor',connection(),{});await tick();
 const result=broken.status('actor',connection());
 assert.equal(result.invoice_check.state,'failed');assert.ok(!JSON.stringify(result).includes('private'));
});

test('real child stderr can update progress before exit without changing captured result', async () => {
 const { spawnJson } = await import('../docker/openclaw-personal-assistant-plugin/runtime.js');
 const events=[];
 const result=await spawnJson({executable:process.execPath,argv:['-e', 'process.stderr.write("INVOICE_PROGRESS {\\"phase\\":\\"registers\\",\\"completed\\":1,\\"total\\":2}\\n");process.stdout.write("{}")'],stdin:null},
  {tool_timeout_seconds:2,max_capture_bytes:1024,max_error_bytes:1024},
  {cwd:process.cwd(),onStderr:progressReader(e=>events.push(e))});
 assert.equal(result.returncode,0);assert.equal(result.stdout,'{}');assert.equal(events[0]?.completed,1);
});

test('policy changes, disconnected account and another active operator cannot reuse or start a check',async()=>{
 let calls=0,finish;
 const checks=createInvoiceChecks(async()=>{calls++;return new Promise(r=>finish=r);});
 checks.start('a',connection(),{});await tick();
 assert.equal(checks.start('b',connection(),{}).invoice_check.state,'busy');
 const changed=connection();changed.access.binding.policy_revision='two';
 assert.equal(checks.status('a',changed).invoice_check.state,'unknown');
 assert.equal(checks.start('a',{...connection(),connected:false},{}).invoice_check.state,'unknown');
 assert.equal(calls,1);finish({state:'unknown'});await tick();
});

test('disconnect hides a retained completed check even if selection fields remain present',async()=>{
 const checks=createInvoiceChecks(async()=>({state:'checked',complete:true}));
 checks.start('a',connection(),{});await tick();
 assert.equal(checks.status('a',{...connection(),connected:false}).invoice_check.state,'unknown');
});

test('aging rights evidence does not discard progress but identity and policy changes do',async()=>{
 let finish;
 const checks=createInvoiceChecks(async()=>new Promise(r=>finish=r));
 const first=connection();first.invoice_archive.rights_state='cached';first.invoice_archive.code='archive-configured';
 checks.start('a',first,{});await tick();
 const aged=structuredClone(first);aged.invoice_archive.rights_state='live-recheck-required';aged.invoice_archive.code='archive-live-check-required';
 assert.equal(checks.status('a',aged).invoice_check.state,'running');
 const changed=structuredClone(aged);changed.invoice_archive.file_id='replacement';
 assert.equal(checks.status('a',changed).invoice_check.state,'unknown');
 finish({state:'checked',complete:true});await tick();
});
