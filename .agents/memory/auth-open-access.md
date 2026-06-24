---
name: Auth open-access mode
description: Login was removed for launch; the BFF serves a default admin when there is no session, making all endpoints effectively public.
---

# Auth open-access mode

Login/sign-in was intentionally removed from the PHTN.AI Console product. The
backend was NOT stripped of auth wiring; instead `current_user` (in
`artifacts/api-server/auth.py`) returns `_resolve_user(cookie) or default_user()`.
`default_user()` picks the lowest-id admin (bootstrapping one if the `users`
table is empty) so runs always have a valid `started_by` FK. The websocket
stream auth uses the same fallback.

The frontend dropped the `/login` route + page, the redirect-to-login in the
`Protected`/`ProtectedBare` wrappers, and the logout buttons.

**Why:** the user is launching the app openly ("we don't need login now as we
are launching from here"). This is a deliberate trust-boundary change: any
caller is treated as the default admin, so admin-only APIs (e.g. `/api/users`)
are publicly callable if the BFF is internet-exposed.

**How to apply:** keep auth helpers intact — do not re-add a login gate unless
the user asks. If they later want *some* protection back, gate only the admin
mutation endpoints (internal token / allowlist) rather than reintroducing the
full login flow, to preserve the open run/read experience.
