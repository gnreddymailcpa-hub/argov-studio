# Stage 85E — initial Studio release revision

Base 156ffcbefe1c1563b3ac1a792b7fd1482847fda0. Only backend/core/db.py and backend/core/releases.py change at runtime. Preserve both files before importing them together. Rollback restores both. No migration or direct writes to Atlas are required.

A route upsert may create a release placeholder containing null pending and active fields. Read this as revision zero only for an absent release, an empty object or those null placeholders. The first save matches the exact original placeholder and route revision. A later writer must refresh. Unexpected unversioned release data requires investigation.

Run offline with the Studio dependencies and mongomock-motor installed.

```sh
sha256sum -c STAGE85E.sha256
PYTHONPATH=backend python tests/release85e.py -v
PYTHONPATH=backend python -m unittest discover -s backend/tests -p test_release_controls.py -v
```

These tests use synthetic evidence and mock storage. Their fixture scores must never be used for a real release. Preserve independent approval and the evaluation requirement. A hosted check should only read the initial state and verify route revision 1, release revision 0 and no pending or active release before the Owner submits anything.
