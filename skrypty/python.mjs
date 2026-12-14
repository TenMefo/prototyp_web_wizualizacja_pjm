// Run the Python tools from the same Node project without relying on a cwd or a global Python.
import {spawn} from 'node:child_process';
import {existsSync} from 'node:fs';
import {fileURLToPath} from 'node:url';
import {join} from 'node:path';
const root=fileURLToPath(new URL('../',import.meta.url));
const python=process.env.MIGAJ_PYTHON||join(root,'.venv',...(process.platform==='win32'?['Scripts','python.exe']:['bin','python']));
if(!existsSync(python)&&!process.env.MIGAJ_PYTHON){console.error('Brak .venv. Przygotuj środowisko zgodnie z README.md.');process.exit(1);}
const child=spawn(python,process.argv.slice(2),{cwd:root,stdio:'inherit'});
child.on('error',error=>{console.error(error.message);process.exitCode=1;});
child.on('exit',(code,signal)=>{process.exitCode=code??(signal?1:0);});
