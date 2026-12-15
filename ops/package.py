from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED, ZipInfo
import os
os.chdir(Path(__file__).resolve().parent.parent)
files = """.gitignore .dockerignore .env.example Dockerfile compose.yaml START-HERE.md SECURITY.md AUDIT.md package.json backup.sh deploy.sh restore.sh brand.css support.mjs support.js ADMIN.md CUSTOMER.md launch.mjs launch.js admin.js activation.js activation.mjs billing.js catalog.js cloud.js costs.js extensions.js external.js flows.js market-schema.js marketplace.js organizations.js enterprise.js enterprise.mjs privacy.js legal.js legal.mjs provider-ui.js studio.js teams.js tools.js admin.mjs billing.mjs build.mjs dev.mjs market-api.mjs meter.mjs provider-api.mjs security.mjs tenant.mjs test.mjs worker.mjs index.html welcome.html welcome.mjs ops/access.mjs ops/archive.mjs ops/backup.mjs ops/check.mjs ops/benchmark.mjs ops/fixture.mjs ops/metrics.mjs ops/baseline.json ops/health.mjs ops/preflight.mjs ops/restore.mjs ops/recovery.mjs ops/recovery-test.mjs ops/runtime.mjs ops/server.mjs ops/store.mjs ops/settings.mjs ops/monitor.mjs ops/monitor-test.mjs ops/package.py""".split()
Path('release').mkdir(exist_ok=True)
with ZipFile('release/argov-studio.zip','w',ZIP_DEFLATED) as z:
    for file in files:
        info=ZipInfo(file)
        info.external_attr=(0o100755 if file.endswith('.sh') else 0o100644)<<16
        z.writestr(info,Path(file).read_bytes(),compress_type=ZIP_DEFLATED)
