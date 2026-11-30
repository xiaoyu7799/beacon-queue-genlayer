import assert from 'node:assert/strict';
import {readFile,writeFile} from 'node:fs/promises';
import {encode,read,verifyRun,hash} from './runtime.mjs';

const {log,verified}=await verifyRun();
for(const [tag,reason] of Object.entries({
 'reject-relock':'DRAW_EXISTS','reject-out-of-order':'NOT_CURRENT_OFFER',
 'reject-re-rank':'DRAW_ALREADY_RANKED','reject-double-claim':'QUEUE_CLOSED',
})) {
 assert.equal(verified.find(x=>x.tag===tag)?.contractError,reason,tag);
}
const lock=log.operations.lock;
const key=lock.actor.toLowerCase()+':'+lock.args[0];
const draw=await read(log.address,'get_draw',[key]);
assert.deepEqual(draw,log.snapshots.closed);
assert.equal(draw.state,'CLOSED');
const lockedAt=Math.floor(Date.parse(lock.receipt.created_at)/1000);
const due=1595431050+(draw.round-1)*30;
assert(due>lockedAt+120 && due<=lockedAt+150);
assert.equal(draw.round,draw.beacon.round);
assert.equal(hash(Buffer.from(draw.beacon.signature,'hex')),draw.beacon.randomness);
const seed=draw.beacon.randomness+'|'+key+'|';
const sorted=JSON.parse(lock.args[1]).sort((a,b)=>hash(seed+a).localeCompare(hash(seed+b))||a.localeCompare(b));
assert.deepEqual(draw.order,sorted);
assert.deepEqual(draw.claimed,[sorted[1]]);
assert.deepEqual(draw.skipped,[{wallet:sorted[0],reason:'DECLINED'}]);
const lint=JSON.parse(await readFile('evidence/lint-deployed.json'));
assert.equal(lint.deployedSourceSha256,log.sourceSha256);
assert.equal(lint.exitCode,0);
assert(lint.output.lint.ok&&lint.output.validate.ok);
await writeFile('evidence/verification.json',encode({chainId:61999,address:log.address,
 sourceSha256:log.sourceSha256,sourceMatches:true,verifiedAt:new Date(),transactions:verified,finalizedDraw:draw})+'\n');
