# Dependency and warning notes

The backend pins its direct dependencies in `backend/pyproject.toml` and resolves the complete environment in `backend/uv.lock`. Frontend versions are recorded in `frontend/package.json` and `frontend/package-lock.json`.

PyIceberg 0.12.0 calls `delete` at the start of `Table.overwrite`. A newly created empty table has no matching data files, so the library emits `Delete operation did not match any records`. The following append creates the first data snapshot. Existing tables can produce a delete and append sequence. Tests inspect the actual snapshots and content. The warning is retained.

The locked Next.js 16.5.3 lint configuration uses `eslint-plugin-import` 2.32.0, `eslint-plugin-jsx-a11y` 6.10.2 and `eslint-plugin-react` 7.37.5. Their peer ranges end at ESLint 9, while the project uses ESLint 10.17.0. npm reports peer overrides. Local lint and build passed with the lockfile. Recheck compatibility when those packages publish updated peer ranges.

No release dependency vulnerability or license audit result is recorded.
