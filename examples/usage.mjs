import {readFile} from 'node:fs/promises';
import {chain,read} from '../scripts/runtime.mjs';

const config=JSON.parse(await readFile(new URL('../deployment.json',import.meta.url)));
const evidence=JSON.parse(await readFile(new URL('../evidence/live.json',import.meta.url)));
const examples=evidence.operations;
const quake=Boolean(examples['open-reviewed']);
const owner=(quake?examples['open-reviewed']:examples.lock).actor.toLowerCase();
const reference=process.argv[2] ?? (quake?examples['open-reviewed'].args[0]:examples.lock.args[0]);
await chain();
console.log(JSON.stringify(await read(config.address,quake?'get_case':'get_draw',[owner+':'+reference]),null,2));
