# Ekam Apps, ComWise and the judging process

Checked 25 December 2026. The most useful signal from the host is the boundary it draws between questions that have a verifiable answer and situations that require a person's judgment. That distinction appears in both its product material and the [official scoring rules](02-contract.md).

## Who is running this?

| Entity | Verified relationship | Source and limits |
|---|---|---|
| EkamApps / Ekam Apps | Organizer of Unstop event 1870094, organization ID 1717785. It describes itself as an AI studio in Gurugram, Delhi NCR. | [Event record](https://unstop.com/api/public/competition/1870094), [company profile](https://in.linkedin.com/company/ekamapps), [studio site](https://www.ekamapps.com/). The profile lists 2023 and a 2–10 company-size band. That band is self-reported, not an audited headcount. |
| Ekam Internet LLP | ComWise identifies this Indian LLP as its owner and operator and uses Ekam Apps as its name. | [Product privacy notice](https://www.comwise.app/privacy) and [terms](https://www.comwise.app/terms). [Zauba](https://www.zaubacorp.com/EKAM-INTERNET-LLP-ACD-3696) and [IndiaFilings](https://www.indiafilings.com/search/ekam-internet-llp-ACD-3696) report LLPIN ACD-3696 and 13 Oct 2023 incorporation. Those directories are secondary sources. The event does not specify the contracting entity for an eventual offer. |
| ComWise | The product named in the challenge. Answers from business sources, serves customers and staff under different permissions, and lets people take over. | [Product](https://www.comwise.app/), [access and safety](https://www.comwise.app/security), [social profile](https://in.linkedin.com/showcase/comwiseai/). Treat performance numbers in demos as marketing illustrations. |
| Unstop | Listing, registration, submission and organizer queries. | [Event page](https://unstop.com/hackathons/ekam-ai-build-sprint-chatbot-accuracy-challenge-ekamapps-1870094). The platform is separate from the company making hiring decisions. |

The studio and [ComWise showcase](https://in.linkedin.com/showcase/comwiseai/) link a wider family of products. [TripWise](https://www.tripwiseos.com/) covers tour operations, [EduWise](https://www.eduwiseapp.com/) education administration, [SocialWise](https://www.socialwise.app/) social publishing and [Turrant](https://turrant.ai/) document workflows, also called DocWise in some materials. This helps disambiguate similarly named companies. It gives **no access to, or evidence of, the hidden industries**.

The [parallel GTM internship challenge](https://api.unstop.com/competitions/ekam-gtm-sprint-business-development-internship-challenge-ekamapps-1869785) asks candidates to pitch and sell ComWise. Its 90-day plan, shortlist, presentation format and selection criteria belong to that separate business-development track. Do not import those rules into the chatbot build.

## Who judges?

**No named judge or interviewer was verified.** The [listing](https://api.unstop.com/hackathons/ekam-ai-build-sprint-chatbot-accuracy-challenge-ekamapps-1870094), both round descriptions in the [public event record](https://unstop.com/api/public/competition/1870094), all four kickoff pages, the company site and event-specific searches for judge, mentor, jury, panel and named leaders did not identify a panel. A company role does not establish evaluation duties. An invitation email may later identify an interviewer.

The [leadership page](https://www.ekamapps.com/about) and [studio homepage](https://www.ekamapps.com/) identify the following professionals. The right column is a rehearsal suggestion, **not** a prediction of what a particular person will ask.

| Public role | Published scope | Question worth rehearsing |
|---|---|---|
| Nitin Gupta, founder and CEO | Enterprise technology and digital transformation | What happens when the next business connects a database with unfamiliar relationships, and what does each safe answer cost? |
| Aditya Gupta, chief product officer | Product strategy and finance | What difference would a customer notice between a supported negative, an incomplete result and a human referral? |
| Alok Sinha, AI program manager | Enterprise AI, agent systems and retrieval | Where does the service detect a wrong join, prevent disclosure or stop a slow provider call? |

The documented rank filter is the sum of per-turn scores, followed by a live walkthrough for the top 20–25. There is no substantiated public leaderboard cutoff, human-versus-model breakdown for answer judging, video weight, interviewer assignment, or final hiring formula. The platform's generic numeric field in round two does not supply a rubric.

## Product research with direct implications

| Host evidence | What it supports | A demonstration that fits this challenge |
|---|---|---|
| [ComWise access controls](https://www.comwise.app/security) | Role-scoped answers, source grounding, identity checks, tenant separation and approval before changes | Two sources reuse a session ID. Switch one result, verify the other remains unchanged. Refuse third-party details even when a record exists. |
| [ComWise front page](https://www.comwise.app/) | Conversational order lookup and policy application across channels. The current FAQ describes email in the team's inbox while the event overview groups it with the channels. | Show a purchase lookup, a policy follow-up and a dispute. The challenge needs two HTTP endpoints, no channel integration. |
| [Travel Seasons case](https://www.ekamapps.com/projects/travel-seasons) | Staff questions about live records with role restrictions, interacting with operational data | Build an independent synthetic fixture with bookings, capacities and permissions. Avoid hard-coded retail joins. |
| [Havells case](https://www.ekamapps.com/projects/havells) | Catalog and upgrade decisions governed by rules and customer context | Change a rule or availability flag in a test copy and verify the answer changes for the right reason. |
| [Smartys case](https://www.ekamapps.com/projects/smartys) | A multilingual service process spans channels and transfers context | Keep the relevant user-provided constraints when the language changes. Avoid reusing old query results. |
| [Privacy notice](https://www.comwise.app/privacy) and [security page](https://www.comwise.app/security) | The product describes access checks and action records. The competition has a stronger prohibition on retaining scoring data. | Show an evidence trace only on fictional practice data. Do not switch on production conversation logs to impress an interviewer. |

## Social posts, read as product direction

Public posts accessed 25 December. Direct post links may require login. Their text was also visible on the [ComWise feed](https://in.linkedin.com/showcase/comwiseai/). These are statements by the company, separate from contest requirements.

- [When to involve a person](https://www.linkedin.com/posts/comwiseai_a-lot-of-ai-products-treat-humans-as-the-activity-7534828934811631616-Qw1c) frames exceptions and judgment as human work. Test a pair where asking about a fee is answerable and asking to waive it is a referral.
- [Context on handover](https://www.linkedin.com/posts/comwiseai_customerexperience-support-activity-7533017231996395520-gBUF) emphasizes continuity. In this API a short reason can be helpful. A handoff flag cannot actually transfer a transcript or assign an employee.
- [Tool configuration and testing](https://www.linkedin.com/posts/comwiseai_apis-automation-activity-7534466731650756608-oQz4) describes validating connections before use. Exercise discovery as a read-only role and test a clean deployment with an unseen schema.
- [Ticket visibility](https://www.linkedin.com/posts/comwiseai_ticketing-customerservice-activity-7533741971333509122-Rd2Z) separates customer-facing updates from staff notes. Test schemas containing both a public status and an internal note. Never invent a ticket reference.
- [Payment recovery](https://www.linkedin.com/posts/comwiseai_proactivesupport-payments-activity-7535553956287242241-OxEA) describes a transactional product capability outside this read-only exercise. A payment record cannot authorize a refund.
- [Industry examples](https://www.linkedin.com/posts/comwiseai_over-the-past-few-weeks-ive-shared-how-comwise-activity-7539902368629370880-qAgo) range from travel to broadband and coaching. Use the variety to check generalization. There is no evidence of scoring-set membership.
- The [EkamApps feed](https://in.linkedin.com/company/ekamapps) has posts about data quality and validation, conversational latency, and local control of enterprise data. [Nitin Gupta's GITEX post](https://www.linkedin.com/posts/nitin26gupta_gitex-gitexasia-turrantai-activity-7450473296242065408-c2QZ) concerns a product exhibit, not this event.

## What to bring to the walkthrough

Have one traceable example of the wrong result an apparently valid query would give, one correct rejection, one genuine negative with alternatives and one cross-source isolation test. Use a clean local fixture to demonstrate a change and a failing then passing test. Explain what is still uncertain, especially identity, missing rules and the lack of hidden scores. Only an organizer notice or direct invitation can confirm the actual interview format beyond the published outline.
