# HR redesign: decision record

Owner handoff of 7 December 2026. Each row: requirement, evidence, behaviour built, who it affects, owner decision, status.
"Not enforced" means nothing is blocked or recorded because of it.

| Requirement | Evidence | Behaviour built | Affects | Owner decision | Status |
| --- | --- | --- | --- | --- | --- |
| Daily HR overview separate from the full roster, still connected | Handoff section 6 | Overview at /desk/team (counts, needs attention, today's roster preview). Full roster on its own page /desk/hr-roster, linked both ways and from the HR menu | HR roles | Roster in the HR menu (owner, 1 Dec) | Built, not deployed |
| Named missing-clock-in exception | Handoff section 6 | Names, shift and minutes since start, with "For review only" text. No absence, deduction or discipline is recorded | HR roles | Cutoff and grace not set | Built with the existing 10-minute grace |
| "Off" means not scheduled | Handoff section 7 | Used on the roster and overview. Not absence, not leave | All | Confirmed | Built |
| Requests before the roster on tablet; exceptions first in tablet day list | Handoff section 6 | Layout order by container width; tablet day list sorts people to review first | Tablet | n/a | Built |
| Compact laptop week grid, nothing dropped | Handoff section 6 | Tighter rows (32px); touch cells stay 44px on tablet | Laptop | n/a | Built |
| Backend states kept exactly | Handoff section 5 | Leave Open / Approved / Rejected / Cancelled; Overtime Draft / Approved / Rejected. No "Pending" or "Declined" states. Buttons say Approve and Reject | All | Confirmed | Built |
| Overtime waiting for approval | Existing code: overtime_entry.py | Draft entries (not submitted). Submitting is approving; cancelling marks Rejected. Review opens the record | HR roles | Lifecycle to confirm | Existing behaviour only |
| Leave rejection reason | Handoff section 8 | Not required. Reject changes the status only, as before | HR roles | Open | Not built |
| Server-side permission | Handoff section 10 | hr_daily_api checks HR roles on the server | All | n/a | Built |
| Duplicate submissions | Handoff section 10 | One approve / reject / booking at a time; buttons disabled while working | HR roles | n/a | Built |
| Success only after the operation succeeded | Handoff section 10 | Alert shown after the server call returns; failures show an error | HR roles | n/a | Built |
| Overnight shifts | Handoff section 8 | Shift end at or before start is treated as next day; clock-in window 2 hours either side | HR roles | Open | Built, to confirm |
| Copy last week | Handoff section 8 | Unchanged existing behaviour (fills empty days of all departments). Not changed | HR roles | Open | Unchanged |
| Offline clock-in writes | Handoff section 8 | Not built | Kiosk | Open | Not built |
| PIN policy | Existing code: team_api.py | Unchanged: 4 digits, stored as hash, 5 tries, 5-minute lock | Kiosk | Open | Unchanged |
