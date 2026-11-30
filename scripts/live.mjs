import assert from 'node:assert/strict';
import {startRun,ensureDeployment,read,hash} from './runtime.mjs';

const run=await startRun(3);
if(run.done) process.exit(0);
await ensureDeployment(run);
const roster=run.accounts.map(account=>account.address.toLowerCase());
const reference='workshop-admission';
const key=roster[0]+':'+reference;
const op=run.operation;
await op('lock','lock',[reference,JSON.stringify(roster),1]);
const locked=await run.snapshot('lock','get_draw',[key]);
const due=1595431050+(locked.round-1)*30;
await op('reject-relock','lock',[reference,JSON.stringify(roster.slice().reverse()),2],0,'FAILURE');
const delay=Math.max(0,(due+5)*1000-Date.now());
if(delay) await new Promise(resolve=>setTimeout(resolve,delay));
await op('rank','rank',[key],1);
const ranked=await run.snapshot('ranked','get_draw',[key]);
assert.equal(ranked.state,'OFFERING');
assert.equal(ranked.beacon.round,locked.round);
const seed=ranked.beacon.randomness+'|'+key+'|';
const expected=[...roster].sort((a,b)=>hash(seed+a).localeCompare(hash(seed+b))||a.localeCompare(b));
assert.deepEqual(ranked.order,expected);
await Promise.all([
 op('reject-out-of-order','respond',[key,true],roster.indexOf(expected[2]),'FAILURE'),
 op('reject-re-rank','rank',[key],roster.indexOf(expected[1]),'FAILURE'),
]);
await op('decline','respond',[key,false],roster.indexOf(expected[0]));
await op('claim','respond',[key,true],roster.indexOf(expected[1]));
await op('reject-double-claim','respond',[key,true],roster.indexOf(expected[1]),'FAILURE');
const closed=await run.snapshot('closed','get_draw',[key]);
assert.equal(closed.state,'CLOSED');
assert.deepEqual(closed.claimed,[expected[1]]);
assert.deepEqual(closed.skipped,[{wallet:expected[0],reason:'DECLINED'}]);
await run.finish();
