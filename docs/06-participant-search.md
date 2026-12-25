# Public participant search

**First pass around 22:17 IST, follow-up at 22:38 IST on 25 December 2026.** No other participant's public repository, demo, technical post, dataset or score was verified. This is a first-evening snapshot. It says little about the difficulty of the field. There may be unindexed, renamed, private or unfinished projects.

## What counts as evidence

A confirmed public artifact should identify this sprint or Unstop 1870094 and demonstrate the author's entry or development work. A matching case-specific file plus the two-endpoint contract is a strong lead. An event listing, a company name, a user who bookmarked the event or a general SQL project alone is insufficient. Evidence of public development would still not establish submission, acceptance or rank. This repository is excluded.

Scope was public metadata, readmes, search results and organizer materials. No member list, participant source download, private group, deployment call, contact request or reuse of any entrant's work was necessary. Keep contest implementations independent under [the originality rules](01-event.md).

## Search log

The GitHub connector returned a validation failure, so the successful queries used GitHub's public search endpoints via the authenticated GitHub CLI. Counts are search responses at that time. Concurrent indexing and our own subsequent commits can change them. Different fields and indexes have different coverage.

| Surface and scope | Queries and observations | Interpretation |
|---|---|---|
| [Repository metadata](https://github.com/search?q=ekam+created%3A%3E%3D2026-12-17+is%3Apublic&type=repositories) | `ekam created:>=2026-12-17` returned 20. A second query for `Ekam in:name created:>=2026-12-25T12:30:00Z` returned two. | The two were this repository and retail installer releases. Several unrelated projects and names predate kickoff. |
| [Exact event README](https://github.com/search?q=%22Ekam+AI+Build+Sprint%22+in%3Areadme+is%3Apublic&type=repositories) | Before the first local push, the full sprint name gave one aggregate list. The quoted challenge subtitle gave four results, including three unrelated 3D education repositories. | No submission signal. A later `ekam sprint in:readme` restricted to recent repositories found this project. |
| [Practice vocabulary](https://github.com/search?q=grihasta+in%3Areadme+is%3Apublic&type=repositories) | `grihasta in:readme` found six unrelated hits. Recent repositories using `ekamapps` or `ComWise` in README returned zero in the respective passes. | Generic matches for the word include unrelated products and literature. |
| [Code search](https://github.com/search?q=%22grihasta_practice_data%22&type=code) | Public API code searches for `grihasta_practice_data`, exact sprint name, `Grihasta Home` + `handoff`, `OrthoPlus` + `Whitefield`, `ekamapps` + `chatbot` and the quoted challenge subtitle returned zero each. | The code index was lagging even our own posts. Code search is an incomplete sample. |
| [Commit search](https://github.com/search?q=%22ekam+ai+build+sprint%22&type=commits) and [issues](https://github.com/search?q=%22Ekam+AI+Build+Sprint%22&type=issues) | One exact sprint commit in an event tracker, no exact issues, no recent commits for the challenge subtitle or Grihasta in the initial pass. | A curator's update is evidence of publicity only. |
| Broader discovery | New since kickoff, metadata searches for `text-to-sql` and `postgresql chatbot` returned seven and one. The recent README combination `source_id db_url handoff` returned two unrelated projects. A broader Hinglish + PostgreSQL + handoff search had 105 results, with only the first page sampled. | No positive attribution. Several results explicitly target a different delivery challenge. Keyword overlap is common. |
| [GitLab](https://gitlab.com/api/v4/projects?visibility=public&search=ekam%20ai%20build%20sprint) | Public projects for `grihasta`, `ekam ai build sprint`, `chatbot accuracy challenge` returned zero each. | No confirmed matching project. |
| [Hugging Face datasets](https://huggingface.co/api/datasets?search=grihasta) and [Spaces](https://huggingface.co/api/spaces?search=ekam%20ai%20build%20sprint) | Same three terms on both endpoints yielded zero for all six checks. | No identified community dataset or demo under these names. |
| [Kaggle datasets](https://www.kaggle.com/api/v1/datasets/list?search=chatbot%20accuracy%20challenge) | Grihasta and the sprint name yielded zero. The challenge subtitle yielded four datasets, all last updated before the event, on Urdu LLM comparison, health data or PII masking. | No event dataset established. Use the organizer's pack as the practice source. |
| Indexed public web | Exact name, event ID, pack filename, company and challenge subtitle in combinations with GitHub, GitLab, Hugging Face, Kaggle, Devpost, DEV, Medium, LinkedIn posts, YouTube, Instagram, X, Threads, Reddit, Discord and Telegram. | Results were mirrors, company material and unrelated matches. No public participant write-up, transcript, dataset or official chatroom verified. A missing search hit cannot rule out a private or unindexed post. |

## Concrete public leads that were checked and excluded

- [Hackathon Radar's list](https://github.com/Hackathon-Radar/hackathons) and [event entry](https://www.hackathonradar.com/database/hackathon/ekam-ai-build-sprint-chatbot-accuracy-challenge-2026) aggregate opportunities.
- [Event Radar's 19 December update](https://github.com/jeevanxx/Event-Rader/commit/b05763357a25c564e5be084ca3d4bb94979f46b6) reviews this event in a [calendar project](https://github.com/jeevanxx/Event-Rader). This cannot be counted as a competitor.
- [E-Kaam AI](https://github.com/prajwal-code22/ekam-AI) describes voice-driven job posting in Nepal. [ekamAi](https://github.com/manoharbhudeti/ekamAi) describes an interview copilot. Name similarity is the only reason to mention these exclusions.
- [Aspirova](https://www.aspirova.org/opportunity/ekamapps-ekam-ai-build-sprint-chatbot-accuracy-challenge-0a5811b7), [College Dostana](https://collegedostana.com/blog/ekam-ai-build-sprint-registration-2026/) and [NextKnock](https://www.nextknock.in/hackathons/ekam-ai-build-sprint-chatbot-accuracy-challenge-92095b3b) relay event details. Publication does not imply participation.

## Follow-up with exact cutoff and alternate spellings

The public [name, description and README query](https://github.com/search?q=%22ekam%22+in%3Aname%2Cdescription%2Creadme+is%3Apublic+created%3A%3E%3D2026-12-25T12%3A30%3A00Z&type=repositories) was limited to projects created from 12:30 UTC on 25 December. It identified this repository and an installer. The full sprint name in README across all dates now found this repository and Hackathon Radar. Of eight projects with Ekam in their name pushed since kickoff, none of the other seven supplied evidence of a sprint entry. A README with only a starter template or a missing description is inconclusive.

For new projects, the three identifiers `handoff db_url source_id` together returned zero README matches. One hit for `Hinglish Postgres chatbot` was a class 7 maths project. The only post-kickoff Grihasta commit found was our own audit. There were zero commit hits for the exact event title, challenge subtitle and practice-data stem in that time window. Re-indexing can change these results.

An independent search widened the vocabulary to ComWise, Turrant, Grihastha, EkamApps and Ekam-AI where applicable. [Hugging Face](https://huggingface.co/api/spaces?search=comwise) returned no matching named model, dataset or Space for the first three terms. [EKAM Brain](https://huggingface.co/api/spaces/dev7070/ekam-brain) predates kickoff and has no event attribution. The [Kaggle dataset index](https://www.kaggle.com/api/v1/datasets/list?search=ekamapps&sortBy=updated) returned zero for EkamApps, ComWise, Ekam-AI and Grihastha. The notebook endpoint required authentication, so the dataset finding does not extend to all notebooks.

[TensorHack](https://tensorhack.com/hackathons/unstop-1870094-7006a80c) has a generic teammate section with no identified entry. [Jamao](https://jamao.in/e/ekam-ai-build-sprint-chatbot-accuracy-challenge) uses 4 January in its header, although the body distinguishes the earlier submission deadline from the uptime obligation. The [official timeline](01-event.md) controls. Product demonstrations under the company name are catalogued separately in the [video review](research/06-video-transcripts.md).

## Later search and how to update the finding

**23:03 IST recheck, 25 December.** A final pass over the same date-scoped repositories, commits and public code results found no attributable entry. With a push-date filter instead of a creation-date filter, the three API markers together found two older, unrelated projects. The four public code queries for the practice stem, event title, fictional business with handoff, and product-location pair with handoff returned zero each. The index also omitted this repository's published evidence, so zero is a weak negative.

Before the freeze, re-run exact event, pack, date and API-shape queries. Exclude this repository and obvious forks or directory listings. Check a self-described entry against the date and event ID before adding a row with URL, time, evidence, artifact type and uncertainty. Retain only public claims, never implementation details or sample dumps. Keep later notes outside the frozen repository. Rank or approach comparisons require public, comparable evidence. No target in the plan should be justified by a guessed competitor score.
