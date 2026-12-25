# Browser and accessibility evidence

On 2026-12-25, `npm run test:e2e` exited 0 in 27.3 seconds with 2 passed and 1 opt-in test skipped. The browser workflow registered synthetic data, edited and approved a proposal, rejected another, published a second version, and checked both Gold totals. The accessibility test ran axe against sign in and all nine workspace screens using WCAG 2 A, AA and 2.1 A, AA tags. It reported no violations in the tested states. It also checked mobile navigation focus and Escape behavior. The separate outage command, `$env:LAKEGUARD_E2E_PROVIDER_OUTAGE='1'; npm run test:e2e -- e2e/provider-outage.spec.ts`, exited 0 in 14.8 seconds with 1 passed.

The first run identified low contrast in secondary text. The dark theme text colors were adjusted and the test passed on rerun. The check covers the rendered states tested and does not establish complete accessibility conformance.

The screenshots in `docs/portfolio/` were captured directly by Playwright from the running application using synthetic data. Reproduce them with `$env:LAKEGUARD_CAPTURE_SCREENSHOTS='1'` and `npm run test:e2e` from `frontend`. The command prints the output directory.
