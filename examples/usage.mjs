import {readFile} from 'node:fs/promises';
import {chain,read} from '../scripts/runtime.mjs';

const config=JSON.parse(await readFile(new URL('../deployment.json',import.meta.url)));
const evidence=JSON.parse(await readFile(new URL('../evidence/verification.json',import.meta.url)));
const publishedKey=evidence.drawKey;
const requested=process.argv[2];
const key=requested ? (requested.includes(':') ? requested : publishedKey.split(':')[0]+':'+requested) : publishedKey;
if(!key) throw new Error('No draw key is present in the published acceptance evidence');
await chain();
console.log(JSON.stringify(await read(config.address,'get_draw',[key]),null,2));
