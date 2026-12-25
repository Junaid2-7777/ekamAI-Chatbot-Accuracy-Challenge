# Event, constraints and source precedence

**Decision date 25 December 2026, India.** The Ekam AI Build Sprint is a solo, free, online recruiting challenge on Unstop. The entry has to work as an internet service after submission. The practice business is a fictional Indian home-furnishings chain. The scoring businesses are undisclosed.

## Where the rules come from

- The [organizer listing](https://unstop.com/hackathons/ekam-ai-build-sprint-chatbot-accuracy-challenge-ekamapps-1870094) and its [readable rendering](https://api.unstop.com/hackathons/ekam-ai-build-sprint-chatbot-accuracy-challenge-ekamapps-1870094) give the eligibility, prizes, broad task, rounds and freeze. EkamApps is the listing author. Unstop hosts the event.
- The [public event record](https://unstop.com/api/public/competition/1870094) supplies exact stage times and submission-field instructions. Under `data.competition` inspect `regnRequirements`, `rounds[].details[]` and `rounds[].submission_types[]`. The event record reported an update on 24 December at 23:10:42 IST. Fields can change. The [Build Weekend page](https://unstop.com/hackathons/ekam-ai-build-sprint-chatbot-accuracy-challenge-ekamapps-1870094/case-submissions/974778) is the entry point for the organizer pack.
- **B1–B4** below identify pages of `Ekam AI Build Sprint kickoff brief.pdf` inside that pack. B1 describes the challenge, B2 the wire contract, B3 the scoring and rules, and B4 originality and submission. The [contract](02-contract.md) identifies the exact version. Use the PDF for implementation detail and meet the stricter operational requirements where the listing and PDF differ.
- Event mirrors such as [Aspirova](https://www.aspirova.org/opportunity/ekamapps-ekam-ai-build-sprint-chatbot-accuracy-challenge-0a5811b7) and [Hackfinch](https://hackfinch.hitmytarget.app/h/ekam-ai-build-sprint-chatbot-accuracy-challenge-2026) are discovery aids only. The [HackathonFinder mirror](https://www.hackathonfinder.in/hackathons/ekam-ai-build-sprint-chatbot-accuracy-challenge) had inconsistent registration information. A time remaining label on an indexed page can be stale.

## Calendar

All dates are in IST (UTC+05:30) unless specified. January dates are in 2027.

| Milestone | Local time | UTC | Evidence and action |
|---|---|---|---|
| Registration window begins | 17 Dec 00:00 | 16 Dec 18:30 | Public event record. This precedes the actual build. |
| Build opens | 25 Dec 18:00 | 25 Dec 12:30 | B1 and round 974778. The build lasts 72 hours. |
| Registration, submission and code freeze | **28 Dec 18:00** | **28 Dec 12:30** | Round 974778, B3–4 and listing. Close all changes early. |
| Explicit scoring availability ends in B3 | 30 Dec 18:00 | 30 Dec 12:30 | Keep the service up beyond this point. |
| Shortlist walkthroughs | 31 Dec 10:00 to 4 Jan 19:00 | 31 Dec 04:30 to 4 Jan 13:30 | Round 1488219. Shortlisted entrants get a slot by email. |
| Longer uptime obligation | Through 4 Jan | Keep through 4 Jan 18:30 UTC at minimum as a buffer | The listing and API submission field both say 4 Jan. No precise cutoff in those instructions. |
| Results and offers | 5 Jan | Time unspecified | Listing. No promise of an offer to every finalist. |

## Entry and prize

The prose names 2024–2028 batches in BE/BTech, MTech, MCA, or BSc/BCA (CS/IT) with up to one year of experience. The form metadata covers students and freshers and includes 2027 and 2028 in its student-year selection. General category tags are broader. Confirm personal eligibility and registration in the actual account. No inference about the entrant's registration follows from possession of the pack.

The stated opportunity is a remote internship with Ekam Apps lasting at least four months. The listing does not establish a stipend, number of offers, cash purse, guaranteed interview beyond the shortlist, or certificate. Referral promotions on the platform are separate. Around 22:05 IST on 25 December the public record returned `registerCount=119`. Other counters differed. This is a transient registration snapshot, unsuitable for predicting rank or completed submissions.

## The three mandatory fields

| Field | What fits all sources | Verification before submitting |
|---|---|---|
| Public GitHub repository | Root URL, meaningful commit history, README explaining the approach in **fewer than 300 words** (B4) | Logged-out access, complete runnable source, count the whole README conservatively, keep longer documentation linked. |
| API base URL | Public HTTPS root, no user authentication or path | From outside the host, exercise both endpoints and outbound PostgreSQL with clean practice credentials. Verify the frozen service matches the repository. |
| Video link | Demonstrate answers on the practice database and explain the approach in 2–3 minutes (B4 and Build Weekend). Target 2:50–2:58 to respect the field's three-minute label. | The field permits Loom, Google Drive or unlisted YouTube. Test anyone-with-link viewing signed out. Hide all credentials, contact details and console history. |

The public round detail marked multiple submissions enabled. It does not prove that a particular user's entry is editable or accepted. Preserve a dated receipt privately and verify all three saved links before the deadline.

## Rules that can end a run

1. Work individually. AI assistance is allowed. Use original solution code. The listing forbids copying participant or public-project code, flags a one-commit dump, and disqualifies near-duplicates. Use outside work for understanding, check ordinary dependency terms, and explain implementation decisions.
2. B4 prohibits hard-coding the sample. Keep sample names, literals, labels and expected answers out of the production path, including examples in prompts and precomputed mappings.
3. B3 allows any provider at the entrant's expense and prohibits storing, logging or exporting scoring database data. Agreeing to a provider's terms alone does not settle that rule. Plan for local database reasoning and restricted outbound model requests.
4. The listing bars further commits or live changes after the freeze. Treat README edits, changes on branches, live configuration or prompt changes, automated dependency updates and redeploys as risks. Finish them beforehand. Make a requested walkthrough change in an isolated local copy without changing the frozen repo or service.
5. The top 20–25 scorers move to a 30-minute video call with a small live change. Neither a detailed round-two rubric nor a tie-break was established. A generic platform score field is insufficient evidence for weighting.

## Unresolved questions for the organizer

Use the listing's organizer query function if clarification is needed. No message has been sent. Until a written answer exists, use the conservative interpretations above.

- May even schema names or transformed metadata go to a hosted model? What minimal in-memory source and conversation state is allowed, and for how long?
- Is the 100–200 message range across databases as B3 states or per database as the listing suggests? How long can a source remain idle? Are connections restricted by IP or TLS configuration?
- What clock applies to relative dates, and may the bot ask a clarification when several records fit? How are partial lists, alternatives and partly supported answers judged?
- What is the expected verification for personal order lookups when the API carries no authenticated customer identity? What happens for a handoff on a dispute whose record exists?
- How are service restarts during scoring handled, and will a source be reconnected? Is any action during the later live interview explicitly exempt from the freeze?
