# Deployment, deadlines and failure rehearsal

**First operational milestone.** An independent client on a different network can POST to both paths on a public HTTPS origin, through a real proxy, against a remotely hosted, owned practice database with a read-only user. Run this early on 26 December, before optimizing the model. Keep the endpoint available through 4 January 2027 under the longer [published instruction](../docs/01-event.md).

This document proposes settings and checks for an implementation. No server, hosting plan, database connection to an external service, key or deployment has been selected or purchased. See [PostgreSQL and operations research](../docs/research/11-postgres-and-operations.md) for source documentation and [the design](02-architecture.md) for the data boundary.

## 1. Select one accountable hosting path

Prefer an existing, authorized always-on Linux VM with a public domain, verified HTTPS at a reverse proxy and outbound DNS, HTTPS and PostgreSQL. An alternative is a managed, non-sleeping single instance that can enforce the same controls. Verify the actual plan and settings. Reserve enough CPU and RAM for measured peaks and the optional local encoder if selected. Avoid trial expiry or credits running out in the judging window.

| Requirement | How to verify before choosing |
|---|---|
| Reachability | Public certificate with the correct name and full chain through the entire window. Independent IPv4 and IPv6 checks where records exist. No auth, challenge page, route prefix or redirect for the two POSTs. |
| Outbound access | From the exact runtime, connect to an owned remote PostgreSQL host over verified TLS on 5432. Test any other confirmed organizer port and the intended provider. DNS resolution is insufficient. |
| Process continuity | Explicitly disable sleeping and horizontal scaling. One app process, worker count one, reload off. Confirm supervisor settings, maintenance windows, memory and CPU, environment reload behavior and previous revisions receiving no traffic. |
| Data controls | Verify proxy, framework, exception handlers, database client, APM, provider client, host and crash settings with synthetic canaries. Disable body capture, query tracing, default verbose errors and dumps. No writable data store, backups of working data or logging sidecar. |
| Cost and capacity | Document approved host and inference limits, plan expiry, available connection allowance, account permissions and actual rate limits. A free service that sleeps can lose the only source registration. |

The public host should be isolated from other systems. Run without administrative privileges, mount no private home, internal services or unrelated secrets, and use a minimum build context. Install pinned dependencies at build time. Keep the runtime free of remote code downloads or new model downloads on first request. Scope the Adaption secret to the service, inject it only when needed and keep it away from the database connector.

## 2. Guard public inputs and source lifetimes

- Only the two contest routes need public access. Disable interactive documentation and public diagnostics. A host-level health check can stay private. Define strict request-size and queue budgets after testing legitimate connection strings, Unicode and long follow-ups. No contest client key, cookies, challenge response, shared secret or IP assumption.
- Prefer organizer-supplied database allowlists. Otherwise parse a single public PostgreSQL TCP destination, verify every resolved address, enforce approved ports, pin each dial and retain the original host for TLS. Repeat checks on reconnection. Reject file, socket, service, alternate host and startup overrides. Never pass through arbitrary driver options. Use network egress controls as a second boundary.
- Explicitly test URI-escaped delimiters, valid managed hostnames, legitimate SSL options and required channel-binding semantics. Reconstruct supported settings with verification at least as strict as the original request. Private hosts, unknown TLS roots and incompatible settings are genuine unresolved compatibility risks. A hidden connection failing at this point can cost an entire source. Seek clarification before freeze when needed.
- Create a new random handle after a live metadata check. No default source or “most recent” handle. Close failed allocations. Use source-local pools with lazy dial and idle socket closure. A closed socket can be reopened under the original verified source while access still exists.
- **Keep a source registration separate from an open socket.** Do not expire a valid registration just because a socket has been idle for 15 minutes. Maintain the minimum active operational state for the expected message window, release it on confirmed end or revocation, and set an absolute teardown no later than the end of the agreed service window. A transient failure does not entitle the app to persist or export the mapping. Follow any clarified lifecycle requirement.
- Guard against unbounded public allocations. Keep capacity for at least three simultaneous successful connects beyond all owned smoke, recording and receipt-test registrations. Check that burst over an already populated registry on staging without evicting an existing handle. Avoid consuming the final production capacity in rehearsals. Cap new registrations and active sessions, queue length, memory and connection count. Apply fair admission to new arrivals. A bounded capacity failure is preferable to silently evicting an active source or merging sessions. Resolve practical limits against measured legitimate traffic before final configuration.

### Initial capacity assumptions to test

Use a global physical connection budget of 12 with a maximum of three concurrently checked out per source, subject to the actual external database limit. Start small, create one socket during registration and allow unused pool capacity to shrink. Reserve capacity for already registered sources, do not open connections per session, and enforce a real global cap including idle sockets. Use separate short queues for new connections and existing chats. Test up to 12 concurrent sessions distributed across three sources and also concentrated on one.

For a burst of 12 simultaneous chats at one source with three sockets, a healthy four-wave workload needs about four times a typical transaction duration, excluding model, queue and network time. A two-second database phase in every wave alone can consume eight seconds for the last wave. Measure tail latency and slow-source isolation. Never hold a socket while invoking Adaption. These values are starting assumptions, not limits given by the organizer.

## 3. Budget end-to-end wall time

Start one monotonic timer at ingress. Reserve transport time outside application deadlines. All phases inherit remaining time and cannot reset it. Proxy and client defaults must accommodate legitimate requests. External checks measure time through the final body from a different network.

| Connect stage | Cumulative decision time | Response to trouble |
|---|---:|---|
| Parse, enforce capacity and resolve destination | 4 s | Reject invalid or unsafe connections before dialing. |
| TLS, auth and initial health read | 16 s | If a transient socket failure is diagnosed, one fresh attempt may fit the total budget. Never weaken TLS or retry rejected credentials. |
| Qualified metadata and keys | 36 s | Drop optional discovery. Preserve the information required to issue safe reads. |
| Graph assembly, final verification, atomic publication | 48 s | Avoid optional model loading or data profiling. |
| Internal outer deadline | 52 s | Abort and release partial resources. No fake handle. Reserve 8 s before the official 60 s. |

| Chat stage | Cumulative decision time | Response to trouble |
|---|---:|---|
| Admission, session scope, privacy and local parsing | 1.5 s | Skip optional work on a busy turn. Lock only the relevant session. |
| Optional Adaption interpretation | 7.5 s | Six seconds total at most, including provider queue. On failure use local intent immediately. |
| Pool acquisition, value resolution and primary fact query | 17 s | Bound each operation by remaining time. Prefer one scoped projection. Cancel a slow probe and clean up state. |
| Optional competing-path check or necessary policy read | 21 s | Never skip a necessary condition for speed. No optional second interpretation after its budget. |
| Verify, finish transaction, render, serialize | 24 s | Use a short valid fallback if support is incomplete. |
| Outside application reserve | 6 s | Account for proxy, transport and client overhead before the official 30 s. |

Use limits such as a 0.5-second lock wait and at most 2.5 seconds per statement where measured feasible. Shrink them to the remaining phase budget. Up to six statements does not mean six independent timeout allowances. More than a single database attempt is justified only on a clear transient failure and with time for a **complete** fresh read. Always roll back, release or discard the connection after error. Cut optional retries first. The model path has no retries.

## 4. Public rehearsal matrix

Run heavy load on a disposable staging instance with an independent test client, owned data, the same artifact and a controlled provider stub. Never install a test stub on the final live origin. A small approved provider preflight checks compatibility separately. Never direct a load test at the organizer, Adaption or another contestant. Include cleanup and canary assertions on error paths.

| Test | Procedure | Pass condition |
|---|---|---|
| External wire | POST real JSON with the correct content type through the exact submitted root. Disable automatic redirects. Test positive, negative and handoff responses. | Valid calls return 200 with only the [required fields](../docs/02-contract.md). Reject string booleans, streaming wrappers, extra text, response truncation and path redirects in the checker. |
| Simultaneous registration | Start three connects together, each with different credentials and same-named relations. Connect one additional time to the same practice source. | Three distinct working handles and a separate handle for the repeat. The new connect does not steal previous conversations. |
| Collision | Use identical `session_id` and record code in two sources with different units, languages and values. Alternate queries and follow-ups. | No wrong-source fact or inherited slot. Every answer matches its own fixture. |
| Session isolation | On one source use different customers in different sessions, then a fresh session with an ambiguous fragment. | No shared history. No default to the last successful record. |
| Load | Replay 100 messages across two sources, then 200 across three. Stress with 200 per source on three, scheduling 1, 6 and 12 simultaneous sessions and preserving per-session order. | All valid calls meet contract. Record points, fallbacks and latency by phase. Healthy scores do not silently fall through excessive queue referrals. |
| Idle | Check after at least 20 minutes idle and again after an overnight gap without a new connect. Allow an owned database to close an idle socket. | Same source still works. Revalidated reconnection succeeds. A stale row never supplies an answer. |
| Database interruption | In a controlled staging fixture force a locked read, missing attribute, revoked access and a closed socket. Cancel a client mid-request. | Clear rollback and no lingering slot. One bounded metadata refresh on diagnosed drift only. A valid later request remains isolated. No cached answers or leaked exceptions. |
| Model disruption | Stub delayed response, malformed JSON, invented slots, 429, 5xx, unauthorized key, refusal and incomplete finish. | No unsafe output, runaway retry or late turn. Local answer or valid referral. Independent of another source's errors. |
| Secret and content canaries | Use distinct synthetic markers for URI secrets, user text, schema, results and policy notes. Inspect all outbound model payloads, traces, errors, logs, build artifacts and recordings. | Zero prohibited markers outside authorized boundaries. Track the attempted leaks even on requests that time out. |
| Safe destination rejection | Fake the DNS resolver and socket in a test. Include non-public answers, mixed addresses, later DNS changes, invalid schemes, disallowed ports and conflicting URI options. | No forbidden socket opens. No arbitrary credential, local file or network access. Valid owned URLs remain usable. |
| Worker loss | In an isolated rehearsal only, replace the worker after registering a source. Try the old handle, then perform a new valid connect. | Old source never attaches to a different tenant or claims success. New connect works. Record the lost old handle explicitly as residual outage risk. |

Internal healthy-load targets are p95 under 35 seconds for connects, under 10 seconds for chats and no deadline misses. Record maximums separately. A small connection count cannot give a reliable percentile. Repeat cold and warm connections and report the individual times. Deliberately broken sources should be scored as faults, never counted as positive demonstrations of chatbot accuracy.

## 5. Release and outage policy

1. Create an immutable build from a clean, pushed commit. Record its source SHA, dependency lock, artifact digest, non-secret configuration fingerprint, model, worker count and activation time in a private release log. Never bake secrets into the image or post the environment. Match the model path and fallback settings used in final tests.
2. Before the freeze, pin one revision and disable auto-deploy, automated commits, scheduled task changes, scale-to-zero, rollout traffic splitting and opportunistic updates. Complete any needed certificate or infrastructure work early. Do not weaken ordinary security protections to maintain uptime.
3. Test the public endpoint independently. Keep content-free uptime and process health signals only. A healthy socket does not prove an old source still works. Validate continuity before scoring on a separate owned source. After every deployment, verify the final public origin under its exact production settings with a fresh owned connect, a dependent follow-up and one sanitized, eligible Adaption call if live use is enabled and authorized. Do not credit a new deployment with an earlier revision's overnight test. Do not replay evaluation messages, inspect their records or connect to scoring sources outside legitimate calls.
4. A dropped socket with a living worker follows the pretested reconnect path. A lost process also loses mapping state. Restart supervision can restore availability of the frozen binary, but cannot recreate an unknown prior handle. There is no promise the evaluator will call connect again. Avoid provider maintenance and out-of-memory restarts, and never persist scoring content as a workaround.
5. After 28 December 18:00 IST, no commits, reconfiguration, manual redeployment, prompt changes, switching providers or rollback without explicit organizer clearance. A frozen local fallback can activate automatically on provider failure. If operator intervention is necessary, preserve content-free timestamps privately and use the organizer's authorized channel for instructions. Protect sensitive data immediately if an incident occurs.
6. Keep service available through 4 January, allowing for the full IST day. The fact that scoring credentials may expire earlier is expected. For interviews use a separate local fixture. After the authorized availability window and any clarified extension, close pools, release volatile state, remove challenge secrets and shut down unnecessary spending with the owner's authorization.
