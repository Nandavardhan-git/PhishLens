import {readFileSync,writeFileSync} from 'node:fs';
import {gunzipSync} from 'node:zlib';
import {createHash} from 'node:crypto';
const model=gunzipSync(readFileSync('artifacts/model.json.gz'));
if (createHash('sha256').update(model).digest('hex')!=='8c766fff8170237fdaa79133699e0ffe562422f828ceb5fd6f12163622f45bfe') throw new Error('Model checksum mismatch');
writeFileSync('artifacts/model.json',model);
