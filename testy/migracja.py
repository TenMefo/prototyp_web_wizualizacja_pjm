"""Audit local data integrity and historical alphabet originals after relocation."""
import hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
archive=ROOT.parent/'Archiwum'
manifest=json.loads((ROOT/'dane/migracja.json').read_text())
def sha(path):
    with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
for name,digest in manifest['sha256'].items():
    assert sha(ROOT/name)==digest,name
for name,digest in manifest['protectedOriginals'].items():
    assert sha(archive/name)==digest,name
alphabet=ROOT/'moduly/alfabet';old=archive/'Prototyp_v2/Silnik_animacji'
# Aktywny silnik i literowanie są celowo rozwijane po migracji; oryginały w Archiwum nadal podlegają pełnej kontroli.
for file in old.rglob('*'):
    if not file.is_file() or file.name in ('index.html','README.md','serwer.mjs','.DS_Store','silnik.mjs','literowanie.mjs','model-dloni.mjs'):continue
    assert sha(alphabet/file.relative_to(old))==sha(file),file.name
for file in (archive/'Prototyp_v2/Litery').rglob('*'):
    if file.is_file() and file.name!='.DS_Store':
        assert sha(alphabet/'referencje'/file.relative_to(archive/'Prototyp_v2/Litery'))==sha(file),file.name
print(f"Sumy SHA-256: {len(manifest['sha256'])} danych + {len(manifest['protectedOriginals'])} chronionych oryginałów; niezmienione kontrolowane kopie i referencje alfabetu zgodne.")
