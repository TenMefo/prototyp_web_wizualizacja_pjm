import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
const base=new URL('../dane/biblioteka/',import.meta.url);
const corrected=new URL('korekta-obrotow-v3/',base);
function selectLibrary(){
  try{
    const index=JSON.parse(readFileSync(new URL('index.json',corrected),'utf8'));
    const hash=createHash('sha256').update(readFileSync(new URL('index.json',base))).digest('hex');
    if(index.sourceIndexSha256===hash&&index.clips?.length===index.rotationAudit?.clips)return corrected;
  }catch{}
  return base;
}
// Never serve a stale derivative after rebuilding the measurement library.
export const activeLibrary=selectLibrary();
