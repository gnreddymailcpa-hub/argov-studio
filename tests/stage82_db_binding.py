"""Pure isolation-name contract assertions; no database or model access."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
from triallens82.protocol import isolated_database
base='argov_stage82_champ'
full='championship-studio-'+base
assert isolated_database(base,base,base)
assert isolated_database(full,full,full,'championship-studio')
assert not isolated_database('test_database','test_database','test_database')
assert not isolated_database(full,full,base,'championship-studio')
assert not isolated_database(full,full,full)
assert not isolated_database(full,full,full,'different-app')
assert not isolated_database(base,'test_database',base)
assert not isolated_database(base,base,'')
assert not isolated_database('x-test_database','x-test_database','x-test_database','x')
print('PASS: exact isolated database binding (9 assertions; no live connection)')
