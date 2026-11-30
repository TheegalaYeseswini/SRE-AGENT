# Frontend build record: frontend-run-014

- Test ID: T-UI-STATIC-01.
- Objective: Validate dashboard linting, TypeScript types, and production bundling.
- Expected result: ESLint, `tsc --noEmit`, and Vite build complete with exit code zero.
- Preconditions: Node 24.21.0; dashboard dependencies installed from `package-lock.json`.
- Inputs: `dashboard/src` TypeScript/React source.
- Procedure: run `npm run lint`, `npm run typecheck`, and `npm run build`.
- Actual result: lint and typecheck passed in run 005; Vite transformed 27 modules and built successfully in 2.89s in run 014. Run 013's sandbox build failed with EPERM; rerunning outside the sandbox passed.
- Verdict: PASS for static checks and build; browser E2E and dashboard render timing are NOT_RUN.
- Raw artifacts: `frontend-static-run-005.txt`, `frontend-build-run-013.txt`, `frontend-build-run-014.txt`.
