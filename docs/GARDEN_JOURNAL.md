# Garden Journal and dashboard design

Design proposal · Spring 2027 · [Season mission](../README.md#spring-2027-mission)

## Rev 02 dashboard baseline

The approved prototype establishes the left menu, compact information density and charcoal palette with green accents. Keep measurements legible and omit decorative artwork. Sample dates, readings, plant positions and counts in the mockup are illustrative. Never seed them into production.

| Decision | First usable version | Later refinement |
| --- | --- | --- |
| A. Workstation | Garden overview, recent activity, compact panels | Synchronized charts with event annotations |
| B. Journal | Chronological table with details | Table and timeline toggle |
| C. Plant tracking | One permanent plant ID per plant event. Use the bed for shared work such as soil testing. | Per-plant yield and treatment comparisons |
| D. Products | Free-text product, numeric amount, unit and method | Suggest previous spellings without maintaining inventory |
| E. Entry | One Log event form with activity-specific fields | Prefill available sensor context |
| F. Navigation | Collapsible desktop sidebar, compact tablet rail and phone bottom navigation with More | Refine after field use |
| G. Data access | Show dates, units, sources and missing data | Sorting, filtering, CSV, revision history, selectable columns, saved views, unit preferences and precision |

Offer soil preparation, soil testing, planting, watering, fertilizer, pruning, neem oil, fungicide, growth observation, harvest and general notes. For pruning capture material, count and reason. For sprays distinguish concentration or dilution from applied volume, record product and method, and allow a target disease for fungicide.

First acceptance test: save a soil preparation entry on a phone with the station disconnected and find it exactly once from a desktop after refresh. Keep the existing monitoring views available throughout.

## First day in the garden

Open the dashboard on a phone beside the 4 × 8 ft bed. See the next task, record the work once and find it later in the season timeline. This must work with the station disconnected. Internet connectivity to the server is assumed for the first release.

1. **Today** shows the active bed and season, next action, upcoming work, recent entries and a persistent Log event action. Start with soil sampling before amendments. Leave sample collection, lab submission and results as separate milestones. Record the grass cutback as background without inventing a date.
2. **Journal** shows newest activity first. Filter by bed, season, plant, event type and source. Offer a date, optional time, event type and short note. Default to the current bed and local date. Allow backdating. Show event-specific fields only when needed.
3. **Soil** pairs lab reports and recommendations with actual fertilizer and amendment history. Record lab, sample ID, method, result, units and date. Keep missing values blank. A recommendation never implies an application.
4. **Plants** begins with sowing batches for Italian heirloom tomatoes and Genovese basil. Assign the three selected tomatoes persistent IDs at transplant. Record position, milestones and harvest weight, flavor and photos per plant or batch.
5. **Conditions** summarizes available readings, source and age. Keep existing weather, risks, charts, solar, camera, power and health views reachable. Show missing or stale data explicitly. Preserve sensor warnings on Today.

Use the existing dark green palette, large tap targets, visible keyboard focus, text status labels and a single-column phone layout. Keep unsaved input on failure. Confirm saves with a link to the entry. Target a routine entry in 15 seconds.

## Data and API proposal

Keep FastAPI, Pydantic, SQLite, HTML/CSS and JavaScript on the existing VM. Add a journal router, migrations and tests. No new service. Back up the database before migrations and test upgrades with a copy containing readings and power samples.

| Record | Relationships and invariants |
| --- | --- |
| Garden, bed, season | A bed persists across seasons. Link beds and seasons through plantings. Allow bed work before a planting exists. |
| Entry | Stable ID, bed, optional season and planting, type, local occurrence date, optional precise UTC time, time zone, UTC creation time, actor, source and notes. Distinguish a date-only record from midnight. |
| Task | Bed, optional season, title, due date, status and completion entry. Complete and append the event in one transaction. A retry returns the same entry. Reopening preserves history. |
| Change history | Append revisions with editor, time and reason. Derive current state from the latest valid revision. Never discard the original. |
| Measurements and actions | Link typed details to entries. Preserve amount, unit, product and treated area for applications. Separate lab results, watering, observations and harvests. |
| Context and attachments | Store sensor ID, reading ID and time offset, or media reference, capture time and provenance. Keep files on the media volume and protect access to originals. |

Proposed endpoints under `/api/garden` include GET overview, GET entries with cursor pagination, POST entries, POST tasks/{id}/complete and POST entries/{id}/revisions. Validate membership, timestamps, types and units on the server. Require a client request ID unique per actor for writes, reject conflicting reuse and return the canonical saved record.

Keep the existing read-only proxy rules in place. Before enabling writes, add narrowly scoped authenticated routes, validate identity at the backend, enforce roles and protect browser writes against CSRF. Viewers read, gardeners record, administrators manage permissions. Device credentials only submit device data. Keep private notes and photos out of public responses. Test denied access first.

## Automation boundaries

For precise events, propose the last valid reading from the assigned station at or before the event within two reporting intervals. Display its age. For date-only events show a labeled daily summary. Never attach today's readings to yesterday's work. Preserve a manual observation separately from a sensor reading. A missing reading or failed photo link must never prevent a save.

Generate milestones from explicit task completions and confirmed device events. Avoid copying routine telemetry into the journal. Future AI suggestions require confirmation. No journal action actuates irrigation or fertilizer equipment.

## Roadmap and acceptance

| ID | Deliverable | Acceptance check |
| --- | --- | --- |
| GJ-001 | Versioned SQLite schema | Upgrade twice without duplicate records or telemetry loss |
| GJ-002 | Bed and season setup | Reuse the bed next season with spring history intact |
| GJ-003 | Manual timeline | Save a backdated grass cutback or sowing with sensors offline, reload and correct it |
| GJ-004 | Today and tasks | Complete soil sampling twice on retry and see one entry |
| GJ-005 | Soil and fertilizer | Distinguish recommendation, planned work and actual dose |
| GJ-006 | Plant history | Trace each selected tomato to a sowing batch |
| GJ-007 | Sensor context | Test stale, missing and backdated readings |
| GJ-008 | Photos and lab attachments | Retrieve a linked file after restore |
| GJ-009 | Harvest and flavor | Sum weights in compatible units by plant |
| GJ-010 | Season report | Reconstruct seed-to-harvest history and identify gaps |

Keep the milestone IDs above stable. Deliver the basic individual plant selector with GJ-002 and the first responsive table and dynamic form with GJ-003 before adding tasks. The first field trial covers GJ-001 through GJ-004. Test on phone and desktop with authorized and unauthorized sessions. Retain manual watering. Offline sync and AI analysis are later work.

## Parallel hardware track

PCB integration waits for VG-CTRL-001 Rev A delivery. Then bench-test sensors and five-minute uploads, verify daytime charging and overnight operation, install the shielded station beside the bed and repeat the day/night check. Record station location and installation date so earlier porch data stays distinct. Bed preparation and manual logging can proceed independently.
