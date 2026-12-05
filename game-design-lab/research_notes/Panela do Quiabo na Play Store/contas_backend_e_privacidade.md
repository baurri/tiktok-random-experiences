# Player accounts, cloud save, minimal backend and minors' data duties for "Panela do Quiabo" (Android + web, Brazil, December 2026)

Research date: 2026-12-04. Exchange rate used for BRL conversions: about R$ 5.91 per USD (close of 24 Nov 2026, [Brasil61](https://brasil61.com/n/dolar-cai-0-27-e-fecha-cotado-a-r-5-91-bras2617522)). Late November 2026 was volatile, between about R$ 5.65 (13 Nov) and R$ 5.94 (19 Nov) ([Brasil61, 13 Nov](https://brasil61.com/n/dolar-fecha-em-r-5-65-apos-sessao-de-estabilidade-bras2617471.amp); [Brasil61, 19 Nov](https://brasil61.com/n/dolar-sobe-e-fecha-cotado-a-r-5-94-bras2617500)). The numbers below round it to R$ 5.9.

## 1. Options, 2026 free tiers and costs at 10k / 100k / 1M monthly players, login-free accounts and linking later

### Takeaway
Cloudflare Workers + D1 is the cheapest fit and sits on infrastructure the owner already uses. It costs roughly $0 at 10k MAU, the $5/month minimum at 100k, and about $30/month (about R$ 180) at 1M, server-side replay validation included. Firebase is also cheap on database costs. But anonymous users count as Auth MAUs above 50k unless you turn on a clean-up that deletes unlinked anonymous accounts after 30 days, which would wipe children's streaks. Supabase becomes very expensive at 1M MAU (about $2,950/month at $0.00325 per extra MAU). Google Play Games Services v2 (PGS) is free and useful for achievements and an optional backup. Google itself says it must not be your primary identity, and it needs a Play Games profile, which supervised children under 13 can only have with parental approval.

### Cited Findings

**Google Play Games Services v2 (sign-in, Saved Games, achievements, leaderboards)**
- PGS v2 splits "sign-in" into platform authentication (silent, automatic at launch, no Sign in button) and in-game authentication, which the developer manages — [Android Developers: Platform authentication](https://developer.android.com/games/pgs/platform-authentication)
- Google says developers "must not use Play Games Services as your game's primary identity system" for in-game accounts, progress or inventory. PGS is a "persistent platform identifier". The Player ID stays the same across devices for the same game, but not always between games — [Platform authentication](https://developer.android.com/games/pgs/platform-authentication)
- Google recommends Sign in with Google, with Google OpenID as the primary in-game identifier, for progress across Android, iOS and web. The PGS Player ID is meant only for reporting Play features such as achievements — [Platform authentication](https://developer.android.com/games/pgs/platform-authentication)
- Players without a PGS profile are asked to create one at launch by default. Developers can turn off this auto prompt in the manifest and show it later, for example after the tutorial or at a reward moment — [Platform authentication](https://developer.android.com/games/pgs/platform-authentication)
- Guest mode is supported: the game converts a local guest session into a permanent in-game account when the player chooses "Save Progress". Google notes that guest-mode progress "is not saved or restored" because it is tied to one device — [Platform authentication](https://developer.android.com/games/pgs/platform-authentication); [Saved Games overview](https://developer.android.com/games/pgs/savedgames)
- "Seamless restore" and the Recall API let a game store a link between the PGS player and the last-used in-game account on Google servers, so a reinstall or new phone restores the account automatically — [Platform authentication](https://developer.android.com/games/pgs/platform-authentication)
- Saved Games: "You are not charged for saved game data". Each save is limited to 3 MB of data plus an 800 KB cover image, and a game may keep any number of saves per player. Data lives in the player's Google Drive (`drive.appdata` scope) — [Saved Games overview](https://developer.android.com/games/pgs/savedgames); [Platform authentication](https://developer.android.com/games/pgs/platform-authentication)
- Saved Games work offline: commits are cached locally and synced when the device reconnects. Conflicts come back as server vs local versions. The game resolves them, or uses a policy such as `RESOLUTION_POLICY_MOST_RECENTLY_MODIFIED` — [Saved Games (Android)](https://developer.android.com/games/pgs/android/saved-games)
- PGS v1 games had to migrate to v2 by May 2026 (announced June 2025) — [Android Developers Blog, June 2025](https://android-developers.googleblog.com/2025/06/get-ready-for-next-generation-gameplay-play-games-services.html)
- Children under 13 with supervised Family Link accounts can create a Play Games profile only with parent approval. Supervised profiles get an auto-generated gamer tag and cannot have friends or public profiles. Without a profile, the child can still play, but profile-dependent features may not work — [Google Play Help: Manage your child's Google Play apps](https://support.google.com/googleplay/answer/7103028); [Google Families Help](https://support.google.com/families/answer/7106960)

**Firebase (Anonymous Auth, Google sign-in, Firestore / Realtime Database)**
- Authentication: 50K MAUs at no cost on both Spark and Blaze. Above that, Google Cloud Identity Platform pricing applies — [Firebase pricing](https://firebase.google.com/pricing)
- Firestore (Standard) free quota on both plans: 1 GiB stored, 50K reads/day, 20K writes/day, 20K deletes/day, 10 GiB/month egress — [Firebase pricing](https://firebase.google.com/pricing)
- Firestore prices above the free quota: $0.03 per 100K reads, $0.09 per 100K writes, $0.01 per 100K deletes. Storage is listed at $0.000205479 per GiB, which appears to be an hourly rate (about $0.15/GiB-month). The fetched page showed one rate table for all listed locations, including southamerica-east1. Treat that as unconfirmed, because Google Cloud prices often vary by region — [Google Cloud Firestore pricing](https://cloud.google.com/firestore/pricing)
- Realtime Database on Spark: 100 simultaneous connections, 1 GB stored, 10 GB/month download. On Blaze: $5/GB stored and $1/GB downloaded above the free amounts — [Firebase pricing](https://firebase.google.com/pricing)
- Cloud Functions are "Not applicable" on Spark, so any server code needs Blaze. Blaze includes 2M invocations/month free, then $0.40/million, plus 400K GB-s and 200K CPU-s free — [Firebase pricing](https://firebase.google.com/pricing)
- App Check is no-cost, "subject to quotas and limits that vary based on attestation provider" — [Firebase pricing](https://firebase.google.com/pricing)
- Anonymous Auth creates "temporary anonymous accounts". `linkWithCredential` upgrades one to Google, email and so on, keeping its data — [Firebase docs: Anonymous auth (Android)](https://firebase.google.com/docs/auth/android/anonymous-auth)
- Optional automatic clean-up deletes anonymous accounts "older than 30 days". It requires the Identity Platform upgrade and spares linked accounts. Only in projects with clean-up enabled do anonymous accounts not count toward usage limits or billing. Firebase also rate-limits new anonymous sign-ups per IP — [Firebase docs: Anonymous auth](https://firebase.google.com/docs/auth/android/anonymous-auth)

**Cloudflare Workers + D1 / KV / Durable Objects**
- Workers Free: 100,000 requests/day and 10 ms CPU per invocation. Workers Paid: $5/month minimum per account, with 10M requests/month included then $0.30/million, and 30M CPU-ms/month included then $0.02 per million CPU-ms — [Cloudflare Workers pricing](https://developers.cloudflare.com/workers/platform/pricing/)
- D1 Free: 5M rows read/day, 100K rows written/day, 5 GB total, 10 databases. D1 Paid: 25B rows read/month included then $0.001/million; 50M rows written/month included then $1.00/million; 5 GB included then $0.75/GB-month. No egress charges, no compute charge, scales to zero — [Cloudflare D1 pricing](https://developers.cloudflare.com/d1/platform/pricing/)
- D1 Free daily limits reset at 00:00 UTC (21:00 in Brasília). When a limit is hit, queries fail until the reset — [Cloudflare D1 pricing](https://developers.cloudflare.com/d1/platform/pricing/)
- Workers KV Free: 100K reads/day, 1,000 writes/day, 1 GB. KV Paid: 10M reads/month then $0.50/million; 1M writes/month then $5.00/million — [Cloudflare Workers pricing](https://developers.cloudflare.com/workers/platform/pricing/)
- Durable Objects: available on Free (SQLite backend only) with 100K requests/day, 13,000 GB-s/day, 5M rows read/day, 100K rows written/day and 5 GB. Paid: 1M requests/month then $0.15/million; 400K GB-s then $12.50/million GB-s. SQLite storage billing was scheduled to start January 2026 — [Cloudflare Workers pricing](https://developers.cloudflare.com/workers/platform/pricing/)

**Supabase**
- Free: $0, 50,000 auth MAUs, 500 MB database, 5 GB egress, 500K Edge Function invocations, 2 active projects, and projects "paused after 1 week of inactivity". Pro: from $25/month with 100,000 MAUs, then $0.00325 per MAU; 8 GB disk then $0.125/GB; 250 GB egress then $0.09/GB; 2M function invocations then $2 per million — [Supabase pricing](https://supabase.com/pricing)
- Anonymous sign-ins have a default IP limit of "30 requests per hour". Supabase recommends invisible CAPTCHA or Cloudflare Turnstile, because anonymous users can be used to "inflate your database size". Anonymous users are never auto-deleted. An anonymous user "loses access to their account when they sign out, clear browsing data, or use another device" — [Supabase docs: Anonymous sign-ins](https://supabase.com/docs/guides/auth/auth-anonymous)

### Inferences

**Cost model (my estimates, not vendor quotes).** Assumptions:
- Daily active players are 30% of MAU.
- Per daily active player per day: 3 API requests (get the day's state, submit the daily run, sync streak and cosmetics), 1 server replay validation of about 100 ms CPU (unmeasured; the real figure depends on the physics engine), about 5 rows/documents written and about 30 rows (D1) or 5 documents (Firestore) read.
- Storage of about 2 KB per player plus about 200 bytes per daily result, kept for 90 days.

| Option | 10k MAU (3k DAU) | 100k MAU (30k DAU) | 1M MAU (300k DAU) | Notes |
|---|---|---|---|---|
| Cloudflare Workers + D1 | $0 if no server replay. Replay is unlikely to fit the 10 ms CPU cap of Workers Free, so realistically **$5/month (about R$ 30)** | **About $5 to $7/month (R$ 30 to 41).** 150K D1 writes/day exceeds the Free plan's 100K/day, so Paid is needed anyway | **About $30/month (about R$ 180):** $5 base + about $5 extra requests (27M/month) + about $17.50 replay CPU (about 900M CPU-ms) + about $2 to $3 storage over 5 GB. Writes (45M/month) stay inside the 50M included | Cheapest and same vendor as the site. Replay validation can run the same TypeScript engine in Workers |
| Firebase (Anon Auth + Firestore + Functions, Blaze) | About $0 (inside free quotas, but Blaze with a card is needed for Functions) | About $3/month for Firestore, plus Auth charges for the 50K MAUs above the free 50K | About $37/month Firestore + about $3 Function invocations + Functions CPU above 200K CPU-s free (price not checked) **+ Identity Platform charges for about 950K MAUs** (tier prices not checked; probably the largest line) | The 30-day clean-up that keeps anonymous accounts unbilled would delete unlinked children's streaks, so it is unusable here |
| Supabase | $0 (Free), but only 2 projects, a pause after 7 inactive days, and 30 anonymous sign-ups/hour/IP | **$25/month (about R$ 148)** (Pro includes 100K MAUs) | **About $2,950/month (about R$ 17,400)** if anonymous users count as MAUs (not confirmed) | The per-MAU price dominates at scale |
| Google PGS v2 | $0 | $0 | $0 | Not a backend: no custom server logic, cannot be primary identity, web support not confirmed |

- The 30-requests/hour/IP anonymous limit (Supabase) and Firebase's per-IP limit on new anonymous sign-ups could bite in schools, or on mobile carriers that put many users behind shared IPs (carrier-grade NAT). This is a general networking assumption, not checked for Brazil. A Cloudflare Worker you control can set its own limits.
- **No explicit login for kids.** All four options can work without one:
  - Firebase Anonymous Auth or Supabase anonymous sign-ins.
  - On Cloudflare, a random install ID created on the device plus a server-issued secret.
  - PGS platform authentication, which is silent but needs a Play Games profile, and a parent's approval for supervised under-13s.
- **The weak point is the same everywhere: losing the anonymous identity** on uninstall, cleared data or a phone change (Supabase documents this explicitly). Recovery paths, all compatible with no personal data:
  - (a) A random "código de recuperação" (recovery code) that a child or parent writes down or screenshots.
  - (b) A link to PGS through the Recall API or seamless restore, when a Play Games profile exists.
  - (c) An optional Sign in with Google link (personal data, so behind a parental gate for under-12s; see section 4).
  - (d) Android device backup or Google Block Store to carry the install secret to a new phone. Not researched this session; check the docs.
- **Web ↔ app link without personal data:** the app shows a short one-time pairing code (or QR), the player types it on the website, and the Worker binds the web's anonymous ID to the app account. This keeps the web daily mode tied to the same streak.

### Gaps
- Identity Platform per-MAU prices above 50K MAUs: the pricing page did not load (truncated). Firebase costs at 100k and 1M are therefore incomplete; check [cloud.google.com/identity-platform/pricing](https://cloud.google.com/identity-platform/pricing).
- Whether Supabase anonymous users count as billable MAUs: neither the pricing page nor the anonymous-auth docs say.
- Whether Firestore prices for São Paulo (southamerica-east1) differ from us-central1: the fetched page showed one table for all regions, which needs checking.
- D1 per-database size limit and Workers paid-plan CPU limit per request: not fetched (see developers.cloudflare.com/d1/platform/limits and /workers/platform/limits).
- PGS leaderboard details (daily reset time zone, tamper protection) and whether PGS can be used from the web version: not researched.
- Real CPU cost of replaying one Panela game server-side: needs measuring. The 100 ms figure is a placeholder.

## 2. Offline-first design: playing without internet, syncing streaks later, conflicts, trusted server time (America/Sao_Paulo), preventing clock tampering

### Takeaway
Treat the server as the only judge of "which day" and of streak state. The client can play offline and queue results, but streak days are credited by the server, using its own clock in America/Sao_Paulo (UTC−3 all year, no DST in 2026/27). A run only counts if the player fetched that day's seed after the day started, and the result arrives within a grace window. Phone clock tampering then gains nothing.

### Cited Findings
- Brazil ended daylight saving time in 2019 (Decreto nº 9.772/2019). The Ministry of Mines and Energy decided against DST for 2026/2027, though the government keeps monitoring and a new decree could bring it back. Press reports on this decision carry different dates, so confirm with MME or Agência Brasil — [Jornal do Brasil, 5 Oct 2026](https://www.jb.com.br/editorias/2026/10/05/horario-de-verao-2026.html); [Mais Goiás, Jul 2026](https://www.maisgoias.com.br/brasil/horario-de-verao-nao-volta-este-ano-diz-ministro/)
- PGS Saved Games cache writes locally while offline and sync on reconnect. Conflicts expose a "server version" and a "local version", and the game must pick one or merge — [Saved Games (Android)](https://developer.android.com/games/pgs/android/saved-games)
- Google's cloud-save guidance: when a local guest account with progress meets an existing cloud save, the game "shouldn't automatically overwrite any data". It should show both progress states and let the player choose — [Saved Games overview](https://developer.android.com/games/pgs/savedgames)
- Indie daily-puzzle write-ups use a date-based public seed (date + game name). They argue a public seed is harmless because it "doesn't let you submit a fake score". Another notes that for a purely client-side daily game "the only person anyone can cheat is themselves" — [DEV: One seed, same puzzle for everyone](https://dev.to/gowtham_r_2002/one-seed-same-puzzle-for-everyone-seeded-rng-for-a-fair-daily-challenge-1h7d); [DEV: A daily logic puzzle with no backend](https://dev.to/solsticioapp/a-daily-logic-puzzle-with-no-backend-at-all-1ef6) (both via search results)

### Inferences
- **Day boundary:** compute `day = floor((serverUtcMs − 3h) / 24h)` on the Worker, or use `Intl` with `America/Sao_Paulo`, so it follows any future DST decree automatically. Never trust the phone's date for crediting.
- **Clock tampering:** if the daily seed can be derived from the date, a player who moves the phone clock forward can preview tomorrow's panela. Two fixes:
  - (a) The server signs and hands out each day's seed only from 00:00 BRT, and records `seed_fetched_at`.
  - (b) Or keep date-derived seeds but accept a daily submission only if the server saw that seed fetched on or after the day started.
- **Offline play:** the daily run needs one online moment (fetching the seed). After that it can be played and submitted later. Accept a day-D submission if it arrives before, say, 23:59 BRT on D+1. Store the server receipt time, and credit the streak to D because of the fetch time, not the client's claim.
- **Streak state:** keep it server-authoritative as `{last_credited_day, current_streak, best_streak, freezes}`. The client shows an optimistic local streak and reconciles on sync. "Freezes", which make up for a missed day, also reduce compulsive pressure (see section 4).
- **Conflict resolution:** for cosmetics and unlocks, use a merge (set union: anything unlocked on any device stays unlocked) rather than "last write wins". Streak values come only from the server. Endless-mode bests can be max-merged.
- **Detecting offline clock changes:** compare the wall clock against a monotonic clock (Android `SystemClock.elapsedRealtime`) between sessions. Only use this to flag, never to punish, since the server already decides.
- **Same-phone multiplayer and endless mode:** fully offline. Nothing in them needs the server except optional cosmetic counters.

### Gaps
- I did not research Cloudflare Workers' exact `Date.now()` behaviour (timer granularity) or `Intl` time-zone support in Workers. Both are believed fine for day-level precision, but check the Workers runtime docs.
- I found no published post-mortem on streak conflict resolution in a casual game. The design above is my own reasoning from general principles.

## 3. Anti-cheat for daily scores and streaks: server replay of a deterministic game, rate limits, Play Integrity, what small games do

### Takeaway
Because Panela's physics is deterministic, the strongest and cheapest defence fits it well. The client sends `{day, seed, input_log}` and the server re-simulates and computes the score itself, ignoring any score the client claims. Add a unique (account, day) constraint for "one counted attempt" and per-account/IP rate limits. On Android, add Play Integrity standard requests (default quota 10,000 per day; raising it must be requested) only on daily submissions and account links. Play Integrity proves "real Play-installed app on a real device", not "honest score".

### Cited Findings
- Server-authoritative pattern: the server "re-runs the player's recorded inputs through a server-side copy of the game logic" and computes the authoritative score. A Reddit daily-puzzle project designed its logic to be deterministic so the server can replay every official run before accepting it — [DEV: Don't trust the score](https://dev.to/gowtham_r_2002/dont-trust-the-score-building-server-authoritative-validation-for-a-prize-based-mobile-game-246i); [Devpost: Noriara](https://devpost.com/software/noriara) (via search results)
- A leaderboard endpoint that blindly accepts a score is "still client-authoritative". Extra layers include score ceilings, statistical outliers (z-score), play velocity and multi-account flags. A trustworthy board "does not require you to solve every cheat" — [Supercraft: Leaderboard cheating, 2026](https://crux.supercraft.host/blog/leaderboard-cheating-public-leaderboard-server-validation-2026/)
- Open Hexagon's anti-cheat uses replays: a tampered client produces random-number results that differ, so the server rejects the replay — [GIGAZINE on Open Hexagon](https://gigazine.net/gsc_news/en/20211110-open-hexagon-against-cheet)
- Game platforms list rate limiting, trust scores, shadow banning and session validation/sealing as anti-cheat tools — [RUN.game Leaderboards API docs](https://series-1.gitbook.io/rundot-docs/v5.9.3/readme/leaderboard)
- **What Play Integrity proves:**
  - `appIntegrity`: the binary is unmodified and Play-recognized (`PLAY_RECOGNIZED`).
  - `accountDetails`: installed or licensed from Play (`LICENSED`).
  - `deviceIntegrity`: a genuine certified device or Google Play Games for PC, with tiers `MEETS_BASIC`, `MEETS_DEVICE` and `MEETS_STRONG` (Android 13+, hardware-backed, recent patch).
  - Opt-in extras: `appAccessRiskVerdict` (apps that capture the screen or control the device), `playProtectVerdict`, `recentDeviceActivity` (unusually many requests in the last hour) and `deviceRecall` (beta: 3 values per device that survive reinstall or reset) — [Play Integrity overview](https://developer.android.com/google/play/integrity/overview)
- Default quota "up to 10,000 total requests per day across all installs", and an increase can be requested. Standard requests take a few hundred ms and handle replay protection automatically, with `requestHash` binding a request digest. Classic requests take seconds and are meant for rare, high-value actions. Google advises against caching verdicts and recommends tiered enforcement instead of block/allow — [Play Integrity overview](https://developer.android.com/google/play/integrity/overview)
- Google says Play Integrity should be used "alongside other signals" and "not as your sole anti-abuse mechanism" — [Play Integrity overview](https://developer.android.com/google/play/integrity/overview)
- The overview page lists no per-request fee (only the quota) — [Play Integrity overview](https://developer.android.com/google/play/integrity/overview)

### Inferences
- **Minimal server pipeline (Worker):**
  1. Authenticate the install token.
  2. Check `(account_id, day)` is not already counted (D1 unique index), which enforces one counted attempt per panela.
  3. Check that the seed was fetched today (section 2).
  4. Re-simulate the input log, capping input count and duration.
  5. Store the server-computed score and update the streak.

  Keep input logs about 30 to 90 days for disputes, then keep only a hash.
- **Determinism risk across JS engines:** client (Android WebView or Chrome V8) and Workers (V8, different version) agree on basic IEEE-754 arithmetic. `Math.sin`, `cos`, `exp`, `pow` and similar functions can differ by engine or version. The physics should avoid them or ship its own implementations. Run a CI test that replays recorded games in both environments. This is a known general issue, not checked for Panela's engine.
- **Multi-account farming** (reinstall to get a new anonymous ID and a second daily attempt):
  - `deviceRecall` (beta) can mark "this device already created an account" or "already submitted today".
  - New accounts can be shown on the board but left out of "ranked" lists until they are a few days old.
  - Play Integrity's `recentDeviceActivity` flags hyperactive devices.
- **Quota:** at 1M MAU (about 300k daily submissions) the default 10k/day Play Integrity quota is about 30× too small. Request an increase, or check only account creation, account links and top-N leaderboard entries.
- **Web daily mode:** Play Integrity does not exist on the web. Use replay validation plus rate limits plus a bot check you control (Cloudflare Turnstile is suggested by Supabase docs). Keep web results in a separate leaderboard, or treat them as lower trust.
- **What small games actually do:** most indie daily puzzles have no backend, so cheating only fools the cheater. Those with prizes or leaderboards replay on the server. For a free, no-prize kids game, replay plus a unique per-day constraint plus rate limits is enough; Play Integrity is optional hardening.

### Gaps
- Cloudflare's Workers Rate Limiting binding and WAF rate-limit rule pricing on Free and Paid: not fetched.
- Whether Firebase App Check with the Play Integrity provider uses up the same 10k/day Play Integrity quota: not confirmed.
- No engineering post-mortem found from a large daily-puzzle game (NYT Games, Wordle clones, etc.) describing its anti-cheat.

## 4. Legal duties: LGPD, ECA Digital (Lei 15.211/2025 + Decreto 12.880/2026), Google Play Families / User Data / Data safety, and the simplest compliant design

### Takeaway
The simplest defensible design is an anonymous, no-personal-data save:
- A random install ID plus a recovery code.
- No name, email, birthdate, advertising ID or location; no chat; no loot boxes; no ads.
- Everything set to the most protective option for everyone.
- A parental area: information on risks, play-time limits and a usage summary.
- An optional, parent-gated "link to Google" for moving to another device.
- Streak rewards that count days played (never time spent), with forgiveness and no nagging notifications.

Two legal points stay uncertain and need a lawyer:
- ECA Digital art. 24 says accounts of users up to 16 must be linked to a guardian's account. Its caput covers all child-directed or likely-accessed services, but it sits in the "Redes Sociais" chapter.
- The decree bans mechanisms that reward time spent, which streak rewards could be read to approach.

### Cited Findings

**LGPD (Lei 13.709/2018)**
- Art. 14 caput: children's and adolescents' data must be processed in their "melhor interesse" (best interest). §1: processing children's data needs specific, highlighted consent from at least one parent or guardian. §3: data may be collected without consent only to contact parents (used once, not stored) or for the child's protection, and never shared with third parties without consent — [Planalto: LGPD](https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2018/lei/l13709.htm)
- **Art. 14 §4 (games):** controllers may not make a child's participation in "jogos, aplicações de internet ou outras atividades" depend on providing personal information beyond what is "estritamente necessárias à atividade" (strictly necessary) — [Planalto: LGPD](https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2018/lei/l13709.htm)
- Art. 14 §5: make reasonable efforts to verify that consent really came from the guardian. §6: information must be simple, clear and accessible, with audiovisual aids where appropriate. Art. 6 III: the necessity principle (minimum necessary data). Art. 18: data subject rights, including deletion. Art. 41: appoint an encarregado (data protection officer) and publish their identity and contact; §3 lets ANPD waive this depending on the entity's size and volume — [Planalto: LGPD](https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2018/lei/l13709.htm)
- Enunciado CD/ANPD nº 1 (22 May 2023): children's and adolescents' data may be processed under any legal basis in LGPD arts. 7 and 11 (not only parental consent), as long as the best interest prevails, assessed case by case. ANPD may restrict specific cases. OAB-SP criticised it — [Felsberg Advogados](https://www.felsberg.com.br/importante-anpd-publica-enunciado-sobre-o-tratamento-de-dados-pessoais-de-criancas-e-adolescentes/); [Lefosse](https://lefosse.com/noticias/alerta/anpd-publica-enunciado-sobre-o-tratamento-de-dados-pessoais-de-criancas-e-adolescentes/); [Migalhas](https://www.migalhas.com.br/depeso/395448/tratamento-de-dados-de-criancas-e-adolescentes)

**ECA Digital: Lei 15.211/2025**
- In force on 17 March 2026 (art. 41-A, added by Lei 15.352/2026; an earlier version under MP 1.319/2025 set six months after publication). The law was published in the DOU on 17 September 2025 — [Planalto: Lei 15.211/2025](https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2025/lei/l15211.htm)
- Scope: IT products and services directed at children and teens or "de acesso provável" (likely to be accessed) by them (art. 1). This explicitly includes internet-connected electronic games, apps and app stores (art. 2, I) — [Planalto](https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2025/lei/l15211.htm)
- Art. 6: "medidas razoáveis desde a concepção" (reasonable measures from design onwards) to prevent risks. Art. 8, I: risk management. **Art. 7: by default, "a configuração no modelo mais protetivo disponível"** (the most protective setting available) for privacy and personal data. Art. 7 §2: do not process children's data in ways that violate privacy. **Art. 8, IV: settings that by default avoid compulsive use** — [Planalto](https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2025/lei/l15211.htm)
- Age assurance: art. 9 §1 requires reliable age verification at each access, with self-declaration banned, but only for content improper for under-18s. App stores and operating systems must check age, enable parental supervision and give apps an age signal through an API (art. 12, I to III). Downloads by minors need parental consent (art. 12 §2). Developers must take steps to receive the age signal (art. 14) and keep their own measures against age-inappropriate content. The digital supply chain is jointly liable (art. 15) — [Planalto](https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2025/lei/l15211.htm)
- **Parental supervision (art. 17):** providers of IT products or services directed at children and teens must offer accessible, easy-to-use supervision tools, a visible notice when supervision is active, and functions to limit and monitor time of use. Art. 17 §4: highest-protection defaults, including limiting features that artificially increase use. Art. 18: parents must be able to restrict purchases, see which adult profiles the child talks to, and access usage metrics — [Planalto](https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2025/lei/l15211.htm)
- **Games:** art. 20 bans loot boxes in games directed at or likely accessed by minors, per the age rating. A loot box is defined as buying random items or advantages without knowing the contents in advance (art. 2, IV). Art. 21: games with user interaction (text, audio, video, content exchange) must follow the art. 16 safeguards of Lei 14.852/2024, and by default limit interaction so that parental consent is assured — [Planalto](https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2025/lei/l15211.htm)
- Art. 22: profiling to target commercial ads at children and teens is banned — [Planalto](https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2025/lei/l15211.htm)
- **Art. 24 caput (scope ambiguity):** applies to "provedores de produtos ou serviços direcionados a crianças e a adolescentes ou de acesso provável por eles". It requires that accounts of users "de até 16 (dezesseis) anos" be linked to a legal guardian's account. Its paragraphs (§§1 to 5) refer specifically to social-network providers, and the article sits in Chapter IX "Das Redes Sociais" — [Planalto](https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2025/lei/l15211.htm)
- Proportionality: obligations are modulated by the product's features, "o número de usuários e o porte do fornecedor" (art. 39). Enforcement is responsive and proportional to risk and business model (art. 34 §2). The semiannual transparency report applies only to providers with more than 1,000,000 users in the age band (art. 31) — [Planalto](https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2025/lei/l15211.htm)
- Sanctions (art. 35):
  - Warning with up to 30 days to fix.
  - Fine up to 10% of Brazilian group revenue. With no revenue, R$ 10 to R$ 1,000 per registered user, capped at R$ 50 million per infraction and adjusted by IPCA.
  - Suspension or prohibition, which only courts can order — [Planalto](https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2025/lei/l15211.htm)

**Decreto 12.880, 18 March 2026 (regulates the ECA Digital)**
- Effective on publication (art. 54). Many duties depend on ANPD rules still pending, including minimum default-security requirements (art. 10) and age-verification standards (arts. 18, 19, 25). ANPD will set staged rollout of age assurance (art. 49) — [Planalto: Decreto 12.880/2026](https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2026/decreto/D12880.htm)
- Age verification is mandatory for prohibited content, products or services (art. 15, I). Self-declaration is barred for unlocking pornography (art. 17, II) and purchases of prohibited products (art. 18). Measures must be proportional to the service's risk (art. 24, I) — [Planalto: Decreto 12.880/2026](https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2026/decreto/D12880.htm)
- A Chambers article summarises the decree as saying self-declaration "não é suficiente para criação de contas ou acesso a conteúdo proibido" (is not enough for account creation or access to prohibited content). It quotes ANPD that "autodeclaração isolada é insuficiente" (self-declaration alone is insufficient) and that ANPD urges caution with intrusive methods such as biometrics — [Chambers and Partners, 23 Jun 2026](https://chambers.com/articles/eca-digital-é-regulamentado-e-anpd-publica-orientações-sobre-verificação-etária). My reading of the decree text found the ban on minors creating accounts only for gambling, loot boxes, pornography, companion and dating services (art. 15 §2). For ordinary services, art. 25 §2 asks app stores and operating systems for a declaration plus a reliable method — [Planalto: Decreto 12.880/2026](https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2026/decreto/D12880.htm)
- App stores and operating systems must provide age signals to providers free of charge, containing only what is needed (no exact birthdate) (art. 25, §1). Receiving a signal does not relieve the provider of responsibility (art. 26 §3). When the provider's result and the signal conflict, the more protective option applies (art. 25 §4) — [Planalto: Decreto 12.880/2026](https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2026/decreto/D12880.htm)
- **Excessive-use mechanisms (art. 9, sole paragraph):** prohibited incentives include hiding natural stopping points, auto-playing new content, **rewarding time spent ("recompensas atreladas ao tempo de uso")**, and excessive notifications. Art. 10 lists manipulative practices, including exploiting age-related vulnerabilities and obstructing or fragmenting parental controls. Streaks are not named — [Planalto: Decreto 12.880/2026](https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2026/decreto/D12880.htm); [Chambers](https://chambers.com/articles/eca-digital-é-regulamentado-e-anpd-publica-orientações-sobre-verificação-etária)
- Age ratings must consider in-game social interaction, loot boxes, compulsive use, microtransactions and manipulative practices (art. 12 §2). Terms of use must state the rating in Portuguese (art. 12 §3 and §4). The risk-impact report applies only above 1 million registered users in the child age band (art. 45). There is no general small-provider exemption — [Planalto: Decreto 12.880/2026](https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2026/decreto/D12880.htm)
- Age-assurance data: minimum necessary, no other uses, no continuous sharing, no profiling. For document checks, keep only the age or age band and delete images immediately (art. 24) — [Planalto: Decreto 12.880/2026](https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2026/decreto/D12880.htm)
- ANPD published preliminary, risk-based age-assurance guidance and a "Radar Tecnológico" on age-assurance mechanisms. A separate ANPD guide on provider scope was expected to go to public consultation from April 2026 (status as of December 2026 not checked) — [ANPD Radar Tecnológico 5](https://www.gov.br/anpd/pt-br/centrais-de-conteudo/documentos-tecnicos-orientativos/radar-tecnologico-5-mecanismos-de-afericao-de-idade.pdf); [Convergência Digital](https://convergenciadigital.com.br/governo/anpd-define-primeiras-orientacoes-sobre-verificacao-de-idade-em-plataformas-digitais/)

**Google Play: Age Signals, Families, User Data, Data safety**
- The Play Age Signals API started returning age signals for eligible users in Brazil on 17 March 2026, to meet ECA Digital requirements. It is in beta, works on Android 6.0+, and returns default age ranges 0-12, 13-15, 16-17 and 18+ (custom ranges possible). The current library is `com.google.android.play:age-signals:0.0.6` — [Android Developers: Use Age Signals API](https://developer.android.com/google/play/age-signals/use-age-signals-api); [Age Signals release notes](https://developer.android.com/google/play/age-signals/release-notes)
- On 29 July 2026 Google announced the Age Signals API for all Play developers globally: Australia and Canada by mid-August, a full global rollout "later this year". Parents control sharing in Family Link, and age ranges "are never shared by default" — [Android Developers Blog, 29 Jul 2026](https://android-developers.googleblog.com/2026/07/google-play-age-signals-api-safer-experiences.html)
- A third-party vendor blog claims sharing becomes mandatory in Brazil in January 2027 and that global responses start 11 December 2026. **Not confirmed on Google pages** — [Didit blog](https://didit.me/ja/blog/brazil-eca-digital-google-play-age-signals/)
- **Families policy, identifiers:**
  - Child-only apps must not transmit AAID, SIM serial, build serial, BSSID, MAC, SSID, IMEI or IMSI.
  - Mixed-audience apps must not transmit them "from children or users of unknown age".
  - Child-only apps targeting API 33+ should not request the `AD_ID` permission, must not read the phone number through TelephonyManager, and may not request location — [Google Play Families policy](https://support.google.com/googleplay/android-developer/answer/9893335)
- **Families policy, SDKs and disclosure:**
  - Child-only apps must not include APIs or SDKs not approved for primarily child-directed services. Mixed-audience apps may include them only behind a neutral age screen, or if they don't collect children's data.
  - Developers must disclose all personal and sensitive information collected from children, including through SDKs (examples: authentication information, device data, Android ID).
  - A privacy policy that accurately reflects practices is required.
  - Target audience, Data safety and IARC answers must be accurate; misrepresentation can lead to removal — [Google Play Families policy](https://support.google.com/googleplay/android-developer/answer/9893335)
- **Families policy, ads and social features:** only Families Self-Certified Ads SDKs, and no interest-based ads for children. Social features need an online-safety reminder, adult management tools and adult action before children can exchange personal information. From 26 August 2026, anonymous chat apps may not target children (this is about chat, not anonymous login) — [Google Play Families policy](https://support.google.com/googleplay/android-developer/answer/9893335)
- **Account deletion (User Data policy):** an app that lets users create an account in the app must offer deletion both in the app and through a web link, and declare the link in the Data safety form. The web path must not force a reinstall — [Play Console Help: account deletion requirements](https://support.google.com/googleplay/android-developer/answer/13327111); [Android Developers Blog, Apr 2023](https://android-developers.googleblog.com/2023/04/giving-people-more-control-over-their-data.html)
- Play Integrity has its own data-safety guidance, and using it means accepting its Terms of Service — [Play Integrity overview](https://developer.android.com/google/play/integrity/overview)

### Inferences

**Simplest compliant design ("Conta Panela" without personal data):**
1. **Identity:** a random 128-bit install ID plus a server secret, created on first launch. No name, email, phone, birthdate, AAID or location; display names are auto-generated (e.g., "Quiabo Valente 042"). This matches LGPD art. 14 §4 (nothing beyond what play strictly needs) and art. 6 III. The install ID is still pseudonymous personal data under LGPD, so a privacy policy and data-subject rights still apply.
2. **Legal basis:** under Enunciado 1/2023, storing progress and validating scores can rest on contract performance or legitimate interest in the child's best interest, instead of parental consent, because the data is minimal and the purpose is the game itself. Anything beyond that (Google account link, optional nickname, analytics) should go behind a parental gate with the art. 14 §1 parental consent, at least for under-12s.
3. **Recovery and phone change:** a recovery code (no personal data), PGS seamless restore when a Play Games profile exists, and an optional parent-approved Sign in with Google.
4. **Age signal:** call Play Age Signals in Brazil (ECA Digital art. 14; Decree art. 26), but design so that every age gets the most protective setup anyway (art. 7). The signal then only decides whether to offer the optional Google link directly (16+) or through a parental gate. Store only the age band, if anything (Decree art. 24).
5. **No chat, no user-generated content, no loot boxes, no ads.** Cosmetics unlock on fixed streak milestones with known rewards, so silhouette reveals are deterministic. Art. 2 IV defines loot boxes as purchases, so free random rewards are probably outside the ban. Deterministic rewards remove the question entirely and also fit the owner's fairness rules.
6. **Streaks vs Decree art. 9 ("rewards tied to time of use") and art. 8 IV (compulsive use):**
   - Reward days played, not minutes played.
   - Offer streak freezes or "catch-up" days.
   - No loss-framing ("you'll lose everything!").
   - Push notifications off by default, and at most one gentle daily reminder if a parent enables it.
   - The daily mode's one counted attempt is itself a natural stopping point.
7. **Parental area (art. 17 and 18):** behind a simple parental gate:
   - Explanation of risks and data practices (art. 16; LGPD art. 14 §6), in Portuguese, plain language, ideally illustrated.
   - Optional daily play-time limit and a local usage summary.
   - A visible notice when supervision is on.
   - Delete-progress button.
   - Purchase restriction is moot while the game is free.
8. **Art. 24 risk:** if a regulator reads art. 24 as covering all "accounts" in child-directed services, an anonymous unlinked save could be challenged. Mitigations:
   - Treat the save as device progress, not an "account" (no login, no profile visible to others).
   - Rely on Google Play's own parental consent for the download (art. 12 §2) and Family Link.
   - Offer an optional "vincular ao responsável" (link to guardian) step.
   This is the main question to put to a Brazilian lawyer.
9. **Google Play paperwork:**
   - Target audience: likely including under-13 bands, which triggers the Families policy.
   - IARC rating.
   - Data safety: declare "App activity / game progress" and an "Other IDs" or "User IDs" item if the install ID is sent; encrypted in transit; deletion available.
   - Privacy policy URL, with the encarregado's contact (LGPD art. 41).
   - Account deletion: an in-app "Apagar meu progresso" button plus a web page where the recovery code requests deletion.
   - Don't include Firebase Analytics, Crashlytics or other SDKs unless confirmed approved for child-directed use.
10. **Scale thresholds:** above 1M users in the child age band, the semiannual transparency report (law art. 31) and the risk-impact report (decree art. 45) kick in. That is exactly the 1M target, so plan for it.

### Gaps
- Resolução CD/ANPD nº 2/2022 (small processing agents): not fetched. My recollection is that it relaxes duties such as appointing an encarregado for small agents. It may not apply to "high-risk" processing, which can include large-scale processing of children's data; verify the text before relying on the small-agent regime.
- Official ANPD guidance specific to games, and the ANPD guide on provider scope (expected consultation from April 2026): current status unknown.
- Whether Firebase, PGS or Google Sign-In are listed as approved for primarily child-directed apps under the Families policy (approved SDK list or "SDK Index" status): not found. Check before including any Google SDK in a child-only app.
- Play Age Signals: user status values (verified, supervised, approval pending, etc.), terms limiting how the signal may be used, and whether calling it becomes mandatory in Brazil. Only the age ranges and the beta status were confirmed.
- No law-firm briefing found that addresses streaks or daily-reward mechanics under Decree art. 9; the Mattos Filho briefing page returned HTTP 403.
- Whether Google Play counts an anonymous install-based save as "account creation" for the deletion policy: not stated. Offering deletion anyway is the safe choice.

## 5. How comparable kid-friendly games handle accounts and saves

### Takeaway
The pattern among the games checked: play without an account by default, with cloud save as an optional extra. Subway Surfers links Facebook, Apple or Game Center for restore. PBS KIDS needs no account at all, and an optional account only saves progress. Toca Boca keeps purchases tied to a store account and makes a parent create its Toca ID account. No title researched forces login on a child, and most avoid chat.

### Cited Findings
- **Subway Surfers:** players can connect to Facebook, Apple or Game Center to save progress and restore it on another device. Friends are added by player tag or QR code, and there is no chat — [eSafety Commissioner (Australia): Subway Surfers](https://esafety.gov.au/key-topics/esafety-guide/subway-surfers)
- **Toca Boca World:** single-player, described as COPPA-compliant, never shows third-party ads. If world progress resets, purchases, characters, outfits and gifts remain. A third-party guide notes that reinstalling wipes local data unless it was backed up to the cloud — [Bitdefender](https://www.bitdefender.com/en-us/blog/hotforsecurity/is-your-child-playing-toca-boca-world-heres-what-you-should-know); [Playgama](https://playgama.com/blog/?p=9901)
- **Toca ID (Toca Boca Days):** all players need a parent or guardian to create the Toca ID account, then add a profile for the child. Not confirmed for Toca Boca World — [Toca Boca help center](https://tocaboca.helpshift.com/hc/en/18-toca-boca-days/faq/144-toca-id-account-creation)
- **PBS KIDS Games:** the privacy policy says neither parent nor child is "required to create an account". Common Sense notes optional child accounts with a custom username, used to save progress and settings. Bark reports the app has no log-in or user names — [PBS KIDS privacy policy](https://api.pbskids.org/privacy); [Common Sense Privacy evaluation](https://privacy.commonsense.org/review/PBS-Kids); [Bark](https://www.bark.us/app-overview/pbs-kids-games/)
- PBS may collect information from parents who create accounts, but accounts are not required for any PBS service — [Pixalate](https://pixalate.com/blog/app-review-series-pbs-kids-games)

### Inferences
- The closest models for Panela are PBS KIDS (no account, local progress, optional parent-side account) and Subway Surfers (optional platform link for restore). The "recovery code + optional parent-gated Google link" design fits both patterns while collecting less than either.
- Toca Boca's split (progress may reset, purchases always persist) suggests what to protect first: cosmetic unlocks, which should never be lost. Streak count can be restored from server state.
- Toca ID's "parent creates the account" model is the standard way to meet guardian-linking rules like ECA Digital art. 24 when a real account is needed. Panela can copy it for the optional cloud link only.

### Gaps
- Stumble Guys (Scopely), Pokémon titles (Pokémon Trainer Club / Nintendo Account child accounts), Duolingo ABC and Sago Mini World: account and save practices not found in this session's searches; nothing reliable to report.
- No source found on how these games changed their Brazilian versions after the ECA Digital took effect (17 March 2026).
