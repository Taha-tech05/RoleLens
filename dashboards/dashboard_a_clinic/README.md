# Dashboard A — Clinic Portal

Synthetic role-based clinic portal used as a RoleLens usability-test target. Contains no real data or real authentication.

## Run

```bash
npm install
npm run dev
```

App runs on http://localhost:3001.

## Demo accounts

| Role | Email | Password |
|------|-------|----------|
| Patient | `sara@example.com` | `patient123` |
| Patient | `omar@example.com` | `patient123` |
| Doctor | `lina@clinic.example` | `doctor123` |
| Doctor | `yusuf@clinic.example` | `doctor123` |

## Structure

- `app/login` — login screen
- `app/patient` — patient dashboard, records, booking
- `app/doctor` — doctor dashboard, patient list, appointments
- `app/api/auth` — login/logout endpoints
- `app/api/bookings` — appointment booking endpoint
- `lib/data.ts` — synthetic seed data (in-memory)
- `lib/auth.ts` — cookie session helpers
- `components/Sidebar.tsx` — shared role sidebar

## Notes

- Auth is a plain httpOnly cookie (`userId.role`) — test-only, not secure.
- Appointments are stored in memory and reset when the server restarts.
- Planted usability issues (T2) are intentionally **not** part of this baseline.
