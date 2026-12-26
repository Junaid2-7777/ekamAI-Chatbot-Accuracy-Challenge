# Submission and live walkthrough

**Hard deadline** is 28 December 2026 at 18:00 IST, 12:30 UTC. Target a verified entry by 15:00 IST. Keep the service online through 4 January 2027. The [event record and brief](../docs/01-event.md) identify the submission fields. The controls below are a proposed rehearsal, not evidence of submission.

## 1. Verify eligibility, originality and access

- [ ] Check the registered account and individual participation for [event 1870094](https://unstop.com/hackathons/ekam-ai-build-sprint-chatbot-accuracy-challenge-ekamapps-1870094). Confirm the degree, 2024–2028 batch and at most one year of experience match the form. Possessing a case file does not verify registration.
- [ ] Read the active Build Weekend requirements again. Save any updated ruling privately. Resolve changes ahead of the freeze. AI assistance is permitted. The entrant owns the design decisions, writes original solution logic and must explain every part. Do not bring another person's implementation into this entry.
- [ ] Verify the actual submission terms against the [license and provenance notes](../docs/08-use-and-provenance.md). Public reading of the repository, exercising the URL and permission to run or redistribute code are different. If a broader grant is required, the owner decides before accepting it.
- [ ] Check Git author and committer on every project commit. Preserve incremental history, clear test evidence and the selected release hash. Use the supplied `Junaid2-7777` identity with the configured project email. Push checkpoints before the cutoff. Avoid a last-minute squashed import.
- [ ] Confirm that no secrets, recorded customer records, test workbooks, raw transcripts, other entrants' code, API traces or provider account details are tracked, including history. Check generated archives and video frames separately.

## 2. The three fields

| Field | What to put in it | Evidence before marking complete |
|---|---|---|
| Public GitHub | [Repository root](https://github.com/Junaid2-7777/ekamAI-Chatbot-Accuracy-Challenge) | Open while logged out. From a clean clone build the selected revision using documented dependencies and separate test configuration. Verify `main` and the deployed artifact point to the same SHA. |
| Live API URL | The real public HTTPS origin, with no path, query, trailing route, auth challenge or embedded secret | The evaluator must be able to append `/connect` and `/chat`. Test the saved string directly from another network against an owned test source. Preserve registration capacity for scoring. Confirm certificate, outbound access, both deadlines, content type, response keys and session continuity. |
| Video | A working anyone-with-link Loom, Google Drive or unlisted YouTube URL | Verify the full recording plays signed out on another device. Keep the video 2–3 minutes and show actual practice answers plus the method. Do not require email approval or local software. |

The repository includes the [service and verification harness](../docs/09-running.md). The public origin is [ekam-support.vercel.app](https://ekam-support.vercel.app). Confirm the live revision separately. Never submit a placeholder host, unrecorded video, screenshot-only proof or locally computed expected scores as a live result.

### Root README budget

Keep the entire README below **300 words**, counting headings, commands and links conservatively. Aim for at most 230. Use roughly 30 for purpose, 80 for method, 40 for refusal and data handling, 45 for running a clean local test, and 35 for limitations and deeper links. Link a separate setup document for longer instructions.

Describe only features in the frozen revision. If Adaption is used solely to prepare synthetic language tests, say that. If runtime interpretation is enabled, explain exactly what reaches it. Include the two endpoint paths, how to set the key without exposing it, and how to obtain the organizer pack independently. No unmeasured accuracy, hidden ranking, unverifiable guarantees or practice constants.

## 3. Record a 2 minute 54 second video

Prepare a large-font terminal or a clean API client with compact, legible JSON, no open mail, personal browser chrome, notification banners, autofill hints, secret tabs or history. Use a separate owned database populated from the pack and an intentionally limited account. The client should build the connect body privately from local configuration. Show that a connection happened without showing the URI. Mask source handles in the recording, never on the actual wire. Verify the sound, cursor and readable responses before recording.

| Time | Screen and action | What to explain |
|---|---|---|
| 00:00–00:14 | Show the public origin and selected short commit ID beside a simple request diagram. | A new business connects once. The challenge is returning the right fact for that customer and handing off missing or protected requests. |
| 00:14–00:33 | Live practice `/connect` with the credential input hidden. Show the successful response shape and duration. | Read-only discovery of tables, keys and relationships. No manually prepared mapping for this business. |
| 00:33–01:00 | Demonstrate [cases 4–5](../docs/04-case-audit.md) using a fresh session. Show actual requests and both replies. | An explicit zero deserves an answer. The follow-up retains the item and size, drops the branch restriction and checks other locations. |
| 01:00–01:24 | Use the Hinglish stock request from case 9 or mixed-language list in case 18. Then show a compact arithmetic example such as case 17. | The service separates an item description, a quantity and a location. Point to how the returned amount was calculated from the current eligible variant. |
| 01:24–01:56 | In a separate session, use a purchase-status question and cancellation eligibility, based on cases 10–12. Avoid customer contact information. | A promise is different from an actual event. The prior purchase stays in scope. Explaining a policy cannot cancel a transaction. |
| 01:56–02:13 | Ask for a route ETA absent from the data or ask to issue a refund. Show the real boolean. | A related fee or assembly time cannot justify a delivery date. A person is needed here. |
| 02:13–02:40 | Show one original synthetic counterexample beside its passing test. Mark it as synthetic. Show the local verification path or a privacy-stub assertion. | Explain the exact role of Adaption, what stays local, and one error that a successful-looking query would hide. A second database or altered fact shows transfer. |
| 02:40–02:54 | Show the actual release report, scope and repository. | State the measured build, denominator, latency and remaining weakness. If no reliable metric is available, show an observable passing behavior and a limitation instead. |

Rehearse with the real candidate. The 19-second connect slot is a target and can be shorter than production latency. If a real connect takes longer, remove the second arithmetic example or shorten the synthetic section. If cutting a wait, visibly label the cut and show actual elapsed time. Keep the final recording within two to three minutes. Preserve connect, practice answers, a dependent follow-up, handoff and explanation. Never replace a failed call with a fabricated response. Any edits must preserve genuine order and timing claims. Rewatch after upload and verify that no raw secrets appear during transitions.

## 4. Freeze checklist

Before handoff, use the following read-only checks from the repository root. These establish revision identity, not that the service is deployed correctly. Verify the runtime's build record separately.

```powershell
git status --short --branch
git log --format="%h %an <%ae> %s"
git rev-parse HEAD
git ls-remote --heads origin main
git diff --check
((Get-Content -Raw -Encoding utf8 README.md) -split '\s+' | Where-Object { $_ }).Count
```

- [ ] Review the [release gates](06-evaluation.md) and [external rehearsal](07-operations.md). Commit any final corrections before the voluntary lock. Rebuild from that exact revision. Compare private build metadata and the live revision. Record deployment, video and smoke-test times in IST and UTC.
- [ ] At the [Build Weekend round](https://unstop.com/hackathons/ekam-ai-build-sprint-chatbot-accuracy-challenge-ekamapps-1870094/case-submissions/974778) enter all three final URLs under the correct account once authorized. Review the saved values and actual platform status. Do not rely on a page that merely displays an editable draft.
- [ ] Record a timestamped receipt privately. Reopen the submitted URL fields and test them signed out. Check the video visibility after processing, the exact repository default branch and both API paths. Do not add the receipt or credentials to Git.
- [ ] Verify no scheduled commits, dependency bots, prompt edits, auto-deployment, scaling or manual rollback will change the frozen project. Keep both the repository and running configuration unchanged after 18:00 IST. No extra commits for documentation, score logs or interview demos.
- [ ] Keep endpoint access through the full 4 January IST day. Scoring access may be deleted earlier. Never depend on the organizer's database for the interview. No hidden outputs should be saved.

## 5. Round two rehearsal

The published filter is the top 20–25 scorers. The event describes a 30-minute video walkthrough and a small live change. The [host dossier](../docs/05-host-and-judging.md) found no confirmed panel or detailed judging rubric. Rehearse an explanation any interviewer can follow. The following timing is practice, not an announced agenda.

| Minutes | Demonstrate | Be ready to defend |
|---|---|---|
| 0–3 | One successful practice turn and one appropriate referral | Why the score rewards both useful answers and restraint |
| 3–8 | Source registry, actual permitted metadata, same session ID across two businesses | Why a SELECT-only role may hide certain key views, and how the design avoids mixed sources |
| 8–13 | Local parser, optional Adaption request with synthetic markers, exact value and grain binding | What cannot leave the host, which errors remain after masking and what happens when the provider fails |
| 13–18 | A wrong naive sum or date, the corrected query and a changed fixture | What a unit test actually rules out, and why agreement between two similar rankings is insufficient |
| 18–26 | Make a small requested change in an isolated copy and run a failing then passing test | Explain each edit. Preserve the release. Allow more time if the interviewer prioritizes this. |
| 26–30 | Show the test report and discuss limits | Identity, incomplete schemas, ambiguous policies, state loss, scope of the results and costs |

Prepare a **separate local copy** of the frozen source with no push destination, no release trigger, synthetic credentials and isolated fixture services. Confirm the interviewer wants changes there. Never push the exercise or connect it to the live contest service absent explicit authorization and a freeze exception.

### Rehearse five modifications

1. Change an eligibility boundary from inclusive to strict. Write below, equal and above tests, then verify an existing exception still wins.
2. Add “all except this location” to the conversation edits. Check retained product, size and unrelated sessions, plus the original location's exclusion.
3. Show all tied cheapest choices in stable order. Add a cheaper ineligible record to prove filtering happens before ranking.
4. Change a single key to a branch-scoped composite key. Insert the same reference with a different price elsewhere. Prove both roles are bound.
5. Simulate a provider refusal or timeout. Verify the deadline, fallback behavior and absence of outbound evidence or private text.

For each drill start with the smallest failing request, identify the responsible module, change only that behavior, rerun the local regression set and name a remaining limitation. Clear the temporary exercise before the next rehearsal. Do not claim a hidden score, a real-money refund, perfect privacy, a confirmed judge's preference or a guaranteed offer.
