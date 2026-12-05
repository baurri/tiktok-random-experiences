# Retention and reward design for a free, no-ads, no-purchase casual game for Brazilian kids, teens and adults (streaks, cosmetic unlocks, character collection), as of December 2026

Scope note: researched 2026-12-04 for "Panela do Quiabo" (merge-drop; Panela do Dia = one counted daily seeded attempt + share card; Panela Livre = endless; Panela da Galera = 2-6 players on one phone). Evidence quality varies a lot. Hard numbers exist mainly for Duolingo (its own blog), retention benchmarks (GameAnalytics, AppsFlyer, Adjust) and Brazilian law (primary text). Evidence on silhouettes, reveal moments and age-specific cosmetic motivation is thin and mostly design commentary. Older evidence is flagged inline.

## 1. Streak systems: how major products use them, measured lift, freezes/repair, streak anxiety, and what to do when a streak breaks

### Takeaway
Streaks measurably lift retention when they are easy to extend and forgiving. Duolingo's best-documented wins came from making the daily requirement smaller, adding freezes and weekend protection, and celebrating milestones. A visibly broken streak, by contrast, reliably lowers later engagement, and streaks are linked (weakly) to compulsive use and distress in adolescents. Products are converging on a "bend, don't break" model: freezes, repair windows, and cumulative counters that never reset (Pokémon GO stamps, Google Play Games restores).

### Cited Findings
**Duolingo: experiment results (relative changes)**
- Separating the streak from the daily XP goal, so one lesson a day keeps the streak alive, gave +3.3% Day-14 retention, +1% daily active learners, and +10.5% more daily learners on a streak after 20 days (+19% among new learners). Downside: fewer learners reached their full daily goal. The post was not dated in what I retrieved. — [Duolingo blog, "Improving the streak"](https://blog.duolingo.com/improving-the-streak)
- About a year after that change, learners on a 7+ day streak were up "over 40%". Just over half of daily learners had a 7+ day streak, up from about a third. — [Duolingo blog, "Improving the streak"](https://blog.duolingo.com/improving-the-streak)
- Before the change, learners who reached a 7-day streak were 2.4x more likely to come back the next day than learners without a streak. Learners on the "intense" daily goal were the least likely to hold a streak, so a demanding daily requirement hurts. — [Duolingo blog, "Improving the streak"](https://blog.duolingo.com/improving-the-streak)
- Jan 31, 2022 post. A new streak-extension animation, with special milestone-day animations, raised the chance a brand-new learner was still active 7 days later by +1.7%. Letting learners equip up to 2 Streak Freezes raised daily active learners by +0.38%. Learners who reach a 7-day streak are 3.6x more likely to finish their course. More than 6 million people had a 7+ day streak. Freezes were refilled with gems (in-app currency), for example 400 gems. — [Duolingo blog, "How the Duolingo streak builds habit" (2022)](https://blog.duolingo.com/how-duolingo-streak-builds-habit)
- The same 2022 post lists Duolingo's design principles:
  - Short streaks feel more rewarding, because going from 2 to 3 days is a +50% jump while 200 to 201 is +0.5%.
  - Satisfying feedback animations.
  - Loss aversion grows as the streak gets longer.
  - Flexibility: citing a University of Pennsylvania and UCLA study, the post argues that some slack motivates more than rigid rules, and that breaking a long streak can make learners give up. — [Duolingo blog (2022)](https://blog.duolingo.com/how-duolingo-streak-builds-habit)
- OLD (May 10, 2017). Weekend Amulet A/B test: daily active users dropped 5-10% on weekends. Learners who could protect their streak over the weekend were 4% more likely to return a week later and 5% less likely to lose their streak. Streak Wager (betting in-game currency that you keep the streak 7 more days): significant gains at D1, D7 and D14, with D7 the largest at +14%. At that time, missing one day reset the streak to zero. — [Duolingo blog (2017)](https://blog.duolingo.com/how-streaks-keep-duolingo-learners-committed-to-their-language-goals)
- Dec 15, 2024 interview with Duolingo's retention Group PM, Jackson Shuttleworth. The team ran 600+ streak and retention experiments in about four years. Flexibility such as freezes was described as a major driver of daily active users. Changing the button wording from "continue" to "commit to my goal" reportedly lifted retention. Caveat: these points come from third-party episode summaries, not the transcript. — [Lenny's Podcast episode page](https://www.lennysnewsletter.com/p/behind-the-product-duolingo-streaks); [episode summary (secondary)](https://metacast.app/podcast/lenny-s-podcast-product-growth-career/Jd3KQZ6s/behind-the-product-duolingo-streaks-jackson-shuttleworth-group-pm-retention-team/N5Y4qfRK)

**Google Play Games: platform-level streaks (current help page, launch date not stated)**
- How a day counts: play any Play-installed game for at least 5 minutes a day, summed across games, and the day closes at local midnight. Missing a day ends the active streak, but the "longest streak" is kept and shown.
- Restores:
  - A restore recovers one missed day within 7 days of the break.
  - Restores are earned at 50, 100 and 365 consecutive days, not bought.
  - A restored day does not count toward milestones or rewards.
- Player controls: notifications for an expiring streak are optional, and the whole streak feature can be switched off in settings.
- Visibility and rewards: streaks show on public profiles. Play Points for each 10-day streak are only being tested with Gold+ members. — [Google Play Help, "About streaks on Google Play Games"](https://support.google.com/googleplay/answer/16562031)

**Pokémon GO: a cumulative model alongside a consecutive one**
- Research Breakthrough stamps: one stamp per day, 7 stamps for a Breakthrough encounter. The stamps do not need to be on consecutive days, and a missed day keeps the stamps already earned. — [theclick.gg guide](https://www.theclick.gg/?p=40641); [Bulbapedia](https://bulbapedia.bulbagarden.net/wiki/Research_Breakthrough)
- Separate catch and PokéStop streaks are consecutive, with a bigger day-7 bonus. One guide lists +2,500 XP and +3,000 Stardust for catch streaks. — [Pokémon GO Hub daily checklist](https://pokemongohub.net/post/guide/your-daily-pokemon-go-task-checklist/)

**Industry login-reward patterns**
- Three common models when a day is missed:
  - Reset to day 1 (most common).
  - "Forgiving" streaks that survive missed days (used by top studios).
  - Spending currency to restore the streak. — [ironSource LevelUp, daily login strategies](https://medium.com/ironsource-levelup/keeping-players-engaged-common-strategies-for-daily-login-by-top-studios-b20d9b595035)
- Escalating rewards for consecutive logins (Dragon City example) create a second layer of short-term goals. — [GameAnalytics/GameRefinery, appointment mechanics](https://www.gameanalytics.com/blog/appointment-mechanics-how-to-keep-your-players-in-game)
- Consecutive vs cumulative rewards: Puzzle & Dragons rewards total login days rather than consecutive ones. Consecutive rewards suit players focused on one game, while cumulative rewards suit people who juggle several games. — [Game Developer, designing daily rewards](https://www.gamedeveloper.com/business/the-science-craft-of-designing-daily-rewards-and-why-ftp-games-need-them)
- Anecdote, not evidence: one Roblox developer's A/B test found daily rewards did not raise total playtime. Other developers replied that daily rewards only work when the game itself is engaging. — [Roblox DevForum thread](https://devforum.roblox.com/t/do-daily-rewards-actually-keep-players-retention/3556728)

**What happens when a streak breaks (academic)**
- Silverman & Barasch, *Journal of Consumer Research* (2023), seven studies:
  - Highlighting an intact streak raised later engagement compared with highlighting a broken one.
  - The drop was strongest when people blamed themselves for the break.
  - The drop was weaker when the streak could be repaired. — [CU Boulder summary](https://www.colorado.edu/business/faculty-research/2023/04/19/or-track-how-broken-streaks-affect-consumer-decisions); [INSEAD listing](https://www.insead.edu/faculty-research/publications/journal-articles/or-track-how-broken-streaks-affect-consumer)
- Barasch: messages that emphasize a broken streak typically don't work, and people drop off once their streak breaks. — [CU Boulder news](https://www.colorado.edu/business/news/2023/04/20/research-streaks-marketing-tech-barasch)
- Silverman suggests apps should not dwell on broken streaks and should offer other ways to keep a streak going. — [UDaily (2024)](https://udel.edu/udaily/2024/march/power-of-streaks-motivation-jackie-silverman)
- A related "Off Track" project found disengagement after a break even when outside events caused it, with the effect fading over time and with new behaviors. This is a funded-PhD project description. — [Wharton Baker Retail Center](https://bakerretail.wharton.upenn.edu/phd-grants/jackie-silverman-2/)
- Wordle scale example: a single 2024 puzzle reportedly ended 5.6 million streaks. — [AOL/Yahoo exclusive](https://www.aol.com/exclusive-wordle-puzzle-ended-5-013624721.html)

**Streak anxiety and compulsive use**
- Belgian survey of 2,483 early adolescents:
  - Taking part in Snapchat streaks was associated with problematic smartphone use, FOMO and lower social-media self-control, but the correlations were weak.
  - Girls were more likely to keep streaks, and kept them longer. — [Telematics and Informatics Reports (Sep 2023), DOAJ](https://doaj.org/article/7e7e45c958c74b29ba203607b6f4a840)
- Egyptian study of teenagers (2025): some put streaks ahead of sleep or study, and some showed emotional distress when a streak was lost. — [MJSM journal article](https://mjsm.journals.ekb.eg/article_422365.html)
- University of Wollongong explainer: frames streaks as negative reinforcement (keep going or lose the promised extra rewards) and notes the Snapchat link to problematic use. This is a secondary source. — [UOW (2024)](https://www.uow.edu.au/media/2024/the-design-tricks-keeping-your-kids-hooked-on-games-and-apps.php)

### Inferences
- The daily unit already fits the evidence. One counted Panela do Dia attempt takes a few minutes, close to Google's 5-minute threshold and to Duolingo's "one lesson keeps the streak" change. Do not add extra requirements to the streak (for example "score X" or "play 3 panelas"). The Duolingo "intense goal" finding says that hurts.
- Unlocks should run on cumulative days, not consecutive ones. A cumulative "Dias de Panela" total, Pokémon GO-stamp style, never resets. The consecutive streak becomes flavor (a flame or badge) plus small extras.
  - This removes the main harm: a child who misses a weekend loses nothing they earned.
  - It also suits Brazilian kids whose phone access is shared, rationed or school-dependent (inference; not measured).
- Freezes should be earned through play, never bought, auto-applied, and capped at 2 equipped (Duolingo cap).
  - A brand fit: name the freeze after Maxixe Pantufa (the slipper = a rest day, "dia de pantufa").
  - Google's rule (restored days don't count toward milestones) is not needed when unlocks run on the cumulative counter.
- When a streak breaks: never show "you lost N days". Show what was kept: total Dias de Panela, best streak, and outfits already earned. Offer a short repair window (Google: 7 days), for example "play 2 panelas today to mend your streak". The Silverman & Barasch result says repairability softens the drop and self-blame worsens it.
- A weekend or holiday grace makes sense for a family audience, since Duolingo saw 5-10% weekend dips. The evidence is 2017-era.

### Gaps
- Not verified this session: the current streak mechanics of Snapchat (paid/free Streak Restore), Royal Match, Candy Crush, Brawl Stars, Clash Royale, Monopoly GO, Subway Surfers and Stumble Guys.
  - From prior knowledge, unconfirmed: most use escalating 7-day login calendars or daily challenges, and Monopoly GO and Candy Crush lean on time-limited events.
  - The report writer should not state specifics for these titles without a source.
- No published retention figures were found for Duolingo's Streak Repair/Earn Back, Streak Society, or friend streaks. Per-feature effects of the 2024 interview were not captured.
- A portfolio case study claiming freezes cut churn by 21% for at-risk users has no primary source. Treat it as unverified.
- No study measures streak anxiety in children under 13 in games specifically. The evidence covers adolescents on Snapchat.

## 2. Reward types for a no-purchase game, what motivates kids vs teens vs adults, and making rewards visible so they confer status

### Takeaway
Cosmetics are powerful status markers for children and teens. The best evidence (UK Children's Commissioner, 2019) shows "default skin" stigma when cosmetics are bought. An earned-only system turns that status into a marker of dedication rather than money, but it still has to avoid making newcomers look "default". Completion and discovery motivations stay fairly stable across ages, while competition drops with age. Milestone celebrations and pre-filled progress (endowed progress) are cheap, proven boosters.

### Cited Findings
- UK Children's Commissioner (2019), interviews with 29 children aged 10-16:
  - Children described paid skins as status markers and reported being mocked for "default" skins.
  - The report warned that children were open to exploitation by spending-oriented design. — [Business Insider coverage](https://www.businessinsider.in/tech/news/kids-who-play-fortnite-say-they-get-bullied-and-shamed-if-they-cant-afford-paid-skins-according-to-a-damning-report-on-gaming-habits/articleshow/71709061.cms); [Daily Telegraph via PressReader](https://www.pressreader.com/uk/the-daily-telegraph/20191022/281908774922589)
- A 2024 study (attributed to Steines et al.) reportedly found that children who hadn't bought skins were bullied in free-to-play games. Only secondary coverage was found. — [Gigazine](https://gigazine.net/gsc_news/en/20240228-kids-bullied-not-buy-skins)
- Quantic Foundry (survey of 466,000+ gamers aged 13-64, Jan 2023-Apr 2025, sample skews young, male, core PC):
  - Age has weak negative correlations with Completion (-.05) and Discovery (-.06), and somewhat stronger ones with Design/customization (-.15) and Power (-.15).
  - Competition falls the most with age, and age explains about twice as much variance in competition as gender does.
  - Children under 13 are not covered. — [Quantic Foundry](https://quanticfoundry.com/?p=2325); [Insight Report](https://quanticfoundry.com/insight-report/); [PC Gamer coverage (older)](https://www.pcgamer.com/study-analyses-gaming-tastes-as-we-age)
- Endowed progress: in a car-wash field study, cards needing 8 stamps but printed as 10 slots with 2 already stamped were completed 34% of the time, vs 19% for blank 8-slot cards. Without a stated reason, the effect appeared mainly when progress was counted in points rather than purchases. — [Nunes & Drèze (2006), paper PDF](https://msbfile03.usc.edu/digitalmeasures/jnunes/intellcont/Endowed%20Progress%20Effect-1.pdf); [Wharton Knowledge](https://knowledge.wharton.upenn.edu/podcast/knowledge-at-wharton-podcast/the-lowdown-on-customer-loyalty-programs-which-are-the-most-effective-and-why/)
- Milestone celebration alone (an animation, no item) lifted new-learner D7 retention by +1.7% at Duolingo. — [Duolingo blog (2022)](https://blog.duolingo.com/how-duolingo-streak-builds-habit)
- Visible vs hidden rewards: when the next unlock is shown, motivation comes from accomplishment (and scarcity). When it is hidden, motivation shifts to curiosity. — [Yu-kai Chou, milestone unlocks](https://yukaichou.com/advanced-gamification/the-power-of-milestone-unlocks-in-gamification-design/)
- Google Play Games shows streaks on public profiles. Private profiles show them only to approved followers. — [Google Play Help](https://support.google.com/googleplay/answer/16562031)
- Industry direction on random rewards: Brazilian press reports that Overwatch removed paid loot boxes in Brazil ahead of the law, and that Overwatch 2, Clash Royale and Clash of Clans had already dropped loot boxes globally. — [Hardware.com.br](https://www.hardware.com.br/noticias/overwatch-remove-loot-boxes-pagas-lei-felca/amp/); [TecMundo](https://www.tecmundo.com.br/voxel/503488-overwatch-perde-loot-boxes-no-brasil-apos-aprovacao-da-lei-felca.htm)

### Inferences
- Reward menu that fits the game and the brand, all deterministic, earned and never random:
  1. **Pot skins** (choose the Panela Livre pot theme from the 11 daily themes, once unlocked).
  2. **Character outfits** (themed shoes and clothes for Quiabo Mocassim, Rei Jiló Tamancão and Maxixe Pantufa).
  3. **Drop or fuse effects** (steam puffs, a shoe-print trail).
  4. **Titles** ("Cozinheiro de Panela Cheia", gender-neutral per project rules).
  5. **Share-card frames/stamps** that appear on the Panela do Dia score card.
  6. **Album/"Caderneta"** collection page.
- Status comes from visibility. Put the earned frame or title on the share card and the equipped outfit on each player's turn in Panela da Galera, where friends see it on the same phone. This is the "dedication, not money" status that an earned-only system allows.
- Avoid "default stigma":
  - Give every player a first cosmetic on day 1 (endowed progress), so nobody looks "default".
  - Hand out early rewards quickly (day 1, 3, 7) and space later ones (30, 50, 100).
  - Never make cosmetics affect score or fairness (project rule: fairness).
- Age split (reasoned, not measured in this session):
  - Kids (6-12): respond most to characters, collection pages, big reveal animations, and concrete "sticker album" metaphors. Panini-style albums are culturally strong in Brazil.
  - Teens: status signalling on share cards and in group play, plus rare effort-gated items (for example a 100-day title).
  - Adults: mastery stats (best score, best streak, history), low pressure, and no nagging.
- No limited-time-only items. The 11 themes recur, so a themed outfit missed this year can be earned again when the theme returns. This keeps the "special" feeling without FOMO scarcity.

### Gaps
- No primary 2024-2026 study was found on cosmetic motivation by age band for under-13s, or on Brazilian children specifically.
- No data was found on how much titles/badges vs outfits vs pot skins each lift retention.
- The Children's Commissioner 2019 report was not read directly, only through coverage.

## 3. Silhouette reveals and mystery unlocks: Pokémon-style silhouettes, collection completion, reveal moments, shareability, drop cadence

### Takeaway
Silhouette-locked characters are a well-established design convention: a hint without the full reveal, driven by curiosity. But no controlled data on their effect was found. The defensible design is a deterministic, visible path to the reveal: show the silhouette and progress from day 1, make the first unlock easy, and make the reveal a celebratory, screenshot-able moment. Randomized reveals should be avoided for a child audience.

### Cited Findings
- Hidden rewards shift motivation from accomplishment to curiosity. — [Yu-kai Chou](https://yukaichou.com/advanced-gamification/the-power-of-milestone-unlocks-in-gamification-design/)
- Showing only a silhouette of a coming reward hints at its type without revealing it. This is a recognized trope ("double unlock"). — [Tropedia, Double Unlock](https://tropedia.fandom.com/wiki/Double_Unlock)
- Indie developer guidance on unlock rosters: make the first few characters easy to unlock to build motivation, and the last ones harder. — [itch.io devlog (Two Tiny Dice, 2021)](https://twotinydice.itch.io/forward/devlog/312836/thoughts-on-a-game-design-decision)
- Designers can stage moments of uncertainty to support different types of curiosity (academic, exploration-focused). — [White Rose eprint, "Designing for Curiosity"](https://eprints.whiterose.ac.uk/id/eprint/229069/1/manuscript_Designing_for_Curiosity.pdf)
- A character encounter used as the payoff of a cumulative 7-stamp path (Pokémon GO Research Breakthrough) shows the "collect days -> meet a creature" structure working at scale. — [Bulbapedia](https://bulbapedia.bulbagarden.net/wiki/Research_Breakthrough)
- Endowed progress (34% vs 19% completion) supports showing a progress meter that starts partly filled. — [Nunes & Drèze (2006)](https://msbfile03.usc.edu/digitalmeasures/jnunes/intellcont/Endowed%20Progress%20Effect-1.pdf)
- Brazilian law defines a "caixa de recompensa" as something bought ("mediante pagamento"), with random items whose content is unknown in advance. A free, earned, deterministic reveal is outside that definition. — [Lei 15.211/2025, art. 2º, IV (Planalto)](https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2025/lei/L15211.htm)

### Inferences
- Structure for the two new shoe-wearing characters:
  - Both appear as dark silhouettes in the Caderneta from day 1. Show their shoe shape as a hint, which is on-brand, and a name hint such as "???".
  - Each has a clear, deterministic challenge with a visible progress bar:
    - Character A: something reachable in the first week, for example 5 total Dias de Panela.
    - Character B: a mid-term goal, for example 20 total days or a Panela Livre milestone.
  - Never "random chance to unlock".
- The reveal moment:
  - A short full-screen animation: silhouette shakes, steam bursts, character steps out showing its shoes.
  - Then a dedicated "Novo personagem!" share card. This is the shareable artifact, like the existing score card.
  - On TikTok, the studio's channel can run "Quem é esse legume de sapato?" silhouette teasers without showing the answer. This matches the project's existing "never show answers" video rule. The answer is earned in-game.
- Cadence (reasoned; no data found): keep characters rare, with outfits as the frequent content.
  - Characters: one roughly every 1-2 months.
  - Outfits: one per daily theme rotation.
  - A new silhouette slot can appear in the Caderneta the moment a character is revealed, so there is always one "next mystery".
- Possible community twist: a collective challenge (for example, the whole player base completes N Panelas do Dia) reveals a silhouette for everyone. This adds a social, non-competitive goal. It needs server counting, so it fits the existing Cloudflare deployment but adds complexity (inference).

### Gaps
- No controlled study or published metric was found on silhouette rosters, collection-completion rates, or reveal-moment virality (TikTok share rates).
- Not researched in depth: Animal Crossing, Fall Guys, Among Us, and Clash Royale unlock animations. No sourced details on how these games pace or stage reveals.

## 4. Daily puzzle games: what keeps people coming back and sharing (Wordle, Connections, Termo/Contexto), archives, streaks on share cards

### Takeaway
The daily-puzzle formula is one shared puzzle per day, brief, with a spoiler-free shareable result. It runs at enormous scale: NYT reported billions of solves in 2025, and Termo reached about 450k daily players about a month after launch in 2022. NYT says it explicitly avoids "hooking" design. Its archive is practice that does not count toward streaks, which protects the meaning of the daily streak.

### Cited Findings
- NYT Games solved-puzzle totals for 2025: more than 11.2 billion across NYT Games, including 4.2 billion Wordle and 1.6 billion Connections. These are year-end figures as reported in the press. — [NBC New York](https://www.nbcnewyork.com/entertainment/entertainment-news/hardest-wordle-connections-games-2025/6436464/)
- Wordle archive:
  - Announced May 7, 2024 for NYT Games / All Access subscribers, going back to June 19, 2021. — [Gizmodo](https://gizmodo.com/wordle-now-lets-you-go-back-and-play-puzzles-you-may-ha-1851462166)
  - Per the NYT help center, archive play counts toward played count, win % and guess distribution (since a 2025 update), but never toward current or max streak. Streaks count only the puzzle played on its release day. — [NYT Help Center, Wordle](https://thenewyorktimeshelpcenter.helpjuice.com/24611727334932-Wordle)
- NYT Games head Jonathan Knight, as reported in a PC Gamer interview: the app should be "time well spent", and "We don't need to hook you, addict you." The quote comes via search excerpt; the full article could not be loaded. — [PC Gamer](https://pcgamer.com/games/puzzle/one-of-wordles-most-requested-features-has-nothing-to-do-with-words)
- Creative Review describes NYT Games UX as built around brevity, clarity and healthy, sustainable habits (summary; page blocked on fetch). — [Creative Review](https://www.creativereview.co.uk/new-york-times-games-wordle-crossplay-design-jonathan-knight/)
- Commentary, not player research:
  - Skipping a day feels like breaking a streak and missing a shared experience.
  - Couples play Wordle, Connections and the Mini together nightly as a ritual. — [Ivey Business School blog (Mar 2025)](https://ivey.uwo.ca/hba/blog/2025/03/the-daily-puzzle-phenomenon-how-nyt-turned-games-into-a-subscription-goldmine)
- Wordle's emoji results grid drove viral spread, and Connections copied the "quick, shareable, competitive" formula. — [Ivey blog](https://ivey.uwo.ca/hba/blog/2025/03/the-daily-puzzle-phenomenon-how-nyt-turned-games-into-a-subscription-goldmine)
- OLDER (2023): NYT monetizes archive access, not the daily puzzle. — [Fast Company](https://www.fastcompany.com/90938716/The%20quest%20to%20create%20the%20next%20Wordle)
- Termo, the Brazilian Wordle (OLDER, 2022):
  - Created by Fernando Serboncini, a Brazilian engineer in Montreal, and launched in early January 2022. — [Wikipedia](https://en.wikipedia.org/wiki/Termo_(video_game))
  - More than 450k daily players about a month after launch. — [Jornal da Paraíba](https://jornaldaparaiba.com.br/_/151173)
  - Added Dueto (2 words) and Quarteto (4 words) as harder variants instead of more daily attempts. — [Olhar Digital (Feb 2022)](https://olhardigital.com.br/2022/02/23/games-e-consoles/o-jogo-alcancar-tanta-gente-me-surpreendeu-diz-criador-do-termo/)
- Termo and Contexto are listed among the trending daily browser games, characterized by one attempt per day. — [Hardware.com.br](https://www.hardware.com.br/?p=286153)

### Inferences
- Panela do Dia already matches the formula: one shared seeded panela, one counted attempt, a share card, and a challenge link.
- Copy NYT's archive rule if an archive is added: past Panelas do Dia playable as practice, never counting toward streak or Dias de Panela. Practice can count toward an "explorer" collection instead.
- Termo's lesson for adding depth without more daily attempts: harder variants (Dueto/Quarteto). A "Panela Dupla" variant could be one earned unlock.
- Share card: show an earned frame/title and total Dias de Panela, not a fragile consecutive streak.
  - This shows dedication without broadcasting a number that a broken streak would make embarrassing.
  - The streak flame could appear only while active, never as "0".
- Brazilian daily-puzzle demand is proven (Termo), and the share card plus challenge link are the main organic channel for a no-ads game.

### Gaps
- No current (2025-2026) player counts were found for Termo or Contexto, and no sourced origin or metrics for Contexto.
- I could not verify whether Wordle's share text includes the streak. From memory it does not (puzzle number + score + grid), but this is unconfirmed.
- No sourced detail was found on Strands, Framed or Globle sharing or streak mechanics.

## 5. Ethics and law for minors: dark patterns, Google Play Families, Brazil's ECA Digital (Lei 15.211/2025), notifications, "earned, never bought"

### Takeaway
Brazil's ECA Digital has been in force since March 17, 2026. It applies to products "likely to be accessed" by minors, which clearly includes a cartoon-vegetable casual game. It:
- bans paid loot boxes;
- requires design and defaults that avoid compulsive use;
- prohibits interfaces that undermine autonomy;
- names "recompensas pelo tempo de uso" (rewards for time of use) and notifications as features that parental-supervision defaults must limit.

The EU's 2025 DSA guidance explicitly calls for streaks to be off by default for minors. The safest design is streaks that cost nothing to lose, opt-in and sparse notifications, no countdown-scarcity, and deterministic, earned-only rewards.

### Cited Findings
**Brazil: Lei 15.211/2025 (ECA Digital), primary text**
- Scope (Art. 1): any IT product or service directed at children and adolescents in Brazil, or likely to be accessed by them. "Likely access" covers sufficient probability of use and attractiveness, ease of access, and significant risk. — [Planalto](https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2025/lei/L15211.htm)
- Art. 8, IV: providers must "desenvolver desde a concepção e adotar por padrão configurações que evitem o uso compulsivo". — [Planalto](https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2025/lei/L15211.htm)
- Art. 17, §4, II: the default settings of parental-supervision tools must limit features that "aumentar, sustentar ou estender artificialmente o uso". Examples given: autoplay, "recompensas pelo tempo de uso, notificações", and other features that may cause excessive use. — [Planalto](https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2025/lei/L15211.htm)
- Art. 17, §4, IV: interfaces that let usage time be seen and limited immediately. — [Planalto](https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2025/lei/L15211.htm)
- Art. 18, §2: providers may not design or manipulate interfaces with the aim or effect of compromising the user's autonomy, decision-making or choice. — [Planalto](https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2025/lei/L15211.htm)
- Art. 2, IV and Art. 20: a loot box is a paid feature giving random virtual items or advantages whose content is unknown in advance. Loot boxes are banned in games directed at, or likely accessed by, children and adolescents. — [Planalto](https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2025/lei/L15211.htm)
- Art. 7: privacy at the most protective level by default. Art. 22: profiling for targeted advertising to minors is banned. — [Planalto](https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2025/lei/L15211.htm)
- Penalties (Art. 35): warning; fine of up to 10% of Brazilian revenue, capped at R$50 million per violation; suspension; ban. Effective date (Art. 41-A): March 17, 2026. — [Planalto](https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2025/lei/L15211.htm)
- Enforcement in 2026:
  - The Ministry of Justice asked the ANPD to monitor games with loot boxes that lack age verification. — [MJSP technical note (gov.br)](https://www.gov.br/mj/pt-br/assuntos/noticias-1/mjsp-pede-a-anpd-que-monitore-jogos-eletronicos-com-caixas-de-recompensa-que-nao-implementaram-verificacao-de-idade/NotaTcnican55.pdf)
  - October 2026 coverage reports a request to investigate six games, including Counter-Strike 2, Call of Duty and Genshin Impact.
  - One report says full enforcement begins in January 2027 (single source, unverified). — [Correio da Manhã (Oct 2026)](https://www.correiodamanha.com.br/economia/justica/2026/10/amp/327183-governo-pede-investigacao-de-seis-jogos-por-risco-de-apostas-a-menores.html)
- Conflicting secondary claim: one source said the ECA Digital does not ban loot boxes, only requires transparency. This is contradicted by the primary text of Art. 20. — [search-result summary of Brazilian commentary; primary text at Planalto](https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2025/lei/L15211.htm)

**Reference standards outside Brazil**
- EU Commission guidelines on protecting minors under DSA Art. 28 (published July 14, 2025, non-binding but used to assess compliance) recommend:
  - turning off by default features that drive excessive use, explicitly including communication "streaks", read receipts, autoplay and push notifications;
  - removing persuasive design aimed mainly at engagement. — [European Commission](https://digital-strategy.ec.europa.eu/en/library/commission-publishes-guidelines-protection-minors); [Taylor Wessing analysis](https://www.taylorwessing.com/en/insights-and-events/insights/2025/07/rd-european-commission-guidelines-on-protection-of-minors-under-the-digital-services-act)
- UK Age Appropriate Design Code, Standard 13 (nudge techniques): don't nudge children toward sharing more data or weakening privacy. Pro-wellbeing nudges, such as encouraging breaks, are endorsed. — [ICO Standard 13](https://ico.org.uk/for-organisations/guide-to-data-protection/ico-codes-of-practice/age-appropriate-design-a-code-of-practice-for-online-services/13-nudge-techniques)
- ICO "top tips for games designers" (Feb 2023):
  - Assess and document risks of time-limited or one-time offers targeted at children.
  - Don't reward children for creating social-media accounts.
  - Risk-assess randomized rewards.
  - Use checkpoints and age-appropriate break prompts.
  - The guidance is under review after the UK Data (Use and Access) Act of June 19, 2025. — [ICO top tips](https://ico.org.uk/for-organisations/childrens-code-hub/top-tips-for-games-designers-how-to-comply-with-the-children-s-code); [ICO news](https://ico.org.uk/about-the-ico/media-centre/news-and-blogs/2023/02/new-guidance-to-industry-issued-for-game-developers-on-protecting-children)
- Prevalence of dark patterns in kids' apps: 20 popular free apps for young children (German-speaking market) all contained multiple deceptive design patterns, with a median of 5.5 per app. — [arXiv 2512.17819, "Playful but Persuasive"](https://arxiv.org/html/2512.17819)

**Google Play Families policy (live document)**
- If any target audience includes children, the Families requirements apply, and non-compliance can mean removal.
  - Disclose all data collected from children, including via SDKs.
  - Apps aimed solely at children may not transmit advertising ID-type identifiers or request location permission.
  - Only certified ad SDKs may be used (not relevant here: no ads).
  - Social features need adult management controls.
  - Apps and SDKs must comply with COPPA, GDPR and other laws.
- Compliant apps can opt into Teacher Approved review, with no guarantee of inclusion. — [Google Play Console Help, Families policy](https://support.google.com/googleplay/android-developer/answer/9893335?hl=en); [Play Console Families program](https://play.google.com/console/about/families/)
- Platform precedent for gentle streaks: Google Play Games streak notifications are optional, and the streak feature itself can be turned off. — [Google Play Help](https://support.google.com/googleplay/answer/16562031)

### Inferences
- A reading of risk, not legal advice:
  - Daily streak rewards are arguably close to "recompensas pelo tempo de uso" (Art. 17 §4 II). A conservative design treats them as features to keep mild, and possible to switch off, for minors.
  - Defensible choices:
    - (a) Unlocks driven by cumulative days, so nothing is lost by stopping.
    - (b) No escalating "come back or lose it" rewards.
    - (c) A visible settings toggle to hide streaks/notifications.
    - (d) No push notifications by default, or a single opt-in daily reminder with neutral wording, never guilt ("O Quiabo está triste...").
    - (e) Optionally a gentle "you've played a lot today" break prompt in Panela Livre (endless), which the ICO endorses as a wellbeing nudge.
- "Earned, never bought, never random":
  - No purchases means no Art. 20 exposure today.
  - Keeping reveals deterministic also avoids building a random-reward mechanic that would become a paid loot box the moment monetization is added later.
- Avoid countdown timers on rewards ("only 3h left!"), one-time-only cosmetics, and anything that makes leaving or skipping feel punished. These are the patterns ICO and DSA flag, and the kind of autonomy-compromising interface Art. 18 §2 targets.
- Data minimization: keep streaks/collection in local storage with no account, no location and no identifiers. This is Families-compatible and fits ECA Art. 7.
  - Challenge links and share cards that go through the OS share sheet are not in-game chat.
  - If any in-game messaging or friend system is ever added, ECA Art. 21 and Play's adult-control rules apply.
- Guilt-trip notifications have no supporting evidence even for retention: Barasch reports that broken-streak messaging doesn't work.

### Gaps
- No ANPD or Executive decree text was found that defines "uso compulsivo" or specifically addresses streaks or daily-login rewards. Coverage mentions regulating decrees, but I did not read them.
- 5Rights Foundation materials (for example "Disrupted Childhood") were not fetched this session.
- The Google Play Families "Teacher Approved" criteria on manipulative design were not read in full.
- No Brazilian guidance specific to notifications for children was found.

## 6. Benchmarks: typical D1/D7/D30 retention for casual/puzzle games on Android in Brazil/LatAm, and what lifts them

### Takeaway
For Android puzzle games in Brazil, recent paid-cohort benchmarks are about 29% D1 and 9% D7 (AppsFlyer Q3 2026). Pooled all-genre medians are much lower: about 22% D1, 3-4% D7 and 0.7% D30 (GameAnalytics 2025). A reasonable "healthy" target band for an organic puzzle game in Brazil is about 30%+ D1, 9-12% D7 and 3-5% D30. The D30 range comes from older (2022-23) data.

### Cited Findings
- AppsFlyer, Q3 2026, Android, paid-media cohorts, 100k+ app dataset, published Nov 5, 2026. No D30 reported.

  | Brazil, Android | D1 | D7 |
  |---|---|---|
  | Puzzle | 29.19% | 9.19% |
  | Match | 25.75% | 8.69% |
  | Hypercasual | 22.64% | 3.76% |
  | Simulation | 19.76% | 3.40% |

  Mexico puzzle: 28.99% D1, 10.17% D7. — [AppsFlyer gaming app benchmarks Q3 2026](https://www.appsflyer.com/?p=549948)
- GameAnalytics 2025 benchmarks, all genres, 16,262 titles with 1,000+ MAU:
  - Median D1 about 22%, top 10% about 40%.
  - Median D7 about 3.4-3.9%.
  - Median D30 about 0.7%.
  - D1, D7 and D30 all declined again in 2025.
  - An earlier Q1 2024 GameAnalytics report found puzzle had the highest D7 of all genres. — [GameDevReports summary](https://gamedevreports.substack.com/p/gameanalytics-mobile-gaming-benchmarks); [GameAnalytics report PDF](https://investgame.net/wp-content/uploads/2025/02/2025-GameAnalytics-Mobile-Gaming-Benchmarks.pdf); [Q1'24 summary](https://gamedevreports.substack.com/p/gameanalytics-benchmarks-in-mobile)
- Adjust, 2025:
  - All gaming apps worldwide: D1 = 27%. — [Adjust Gaming App Insights 2026 (PDF)](https://a.storyblok.com/f/47007/x/20551740ee/gaming-app-insights-report-2026.pdf)
  - LatAm, all app categories: D1 about 16%, D7 about 5% (Brazil 4%), Brazil D14 2%, D30 about 1%. — [Adjust LatAm App Trends 2026 (PDF)](https://investgame.net/wp-content/uploads/2026/06/2026-06-22-latam-app-trends-spotlight-report-2026_wp.pdf)
- OLDER:
  - AppsFlyer Q3 2022: Latin America had the lowest game retention of any region, about 27.7% D1 and 2.5% D30. — [Business of Apps compilation](https://businessofapps.com/?p=96421)
  - Casual/puzzle Android (AppsFlyer 2022-23, secondary): D1 28-32%, D7 9-12%, D30 3.5-5%. — [AppAgent](https://appagent.com/?p=61637)
- Measured lifts from streak/habit features, the only rigorous numbers found:
  - Duolingo: +3.3% D14 from an easier streak rule; +1.7% D7 from milestone animations; +0.38% DAU from a 2-freeze cap; and, older (2017), +14% D7 from the streak wager and +4% week-later return from the weekend amulet. — [Duolingo 2022](https://blog.duolingo.com/how-duolingo-streak-builds-habit); [Duolingo, Improving the streak](https://blog.duolingo.com/improving-the-streak); [Duolingo 2017](https://blog.duolingo.com/how-streaks-keep-duolingo-learners-committed-to-their-language-goals)

### Inferences
- Benchmarks are mostly paid-UA cohorts. A no-ads game with no paid acquisition will get organic and share-link installs. Their retention may be higher (intent) or lower (curiosity clicks from a challenge link). Measure D1/D7/D30 separately by acquisition source: Play Store search, challenge link, TikTok.
- Being well above the pooled medians is normal for puzzle games. Compare against the Brazil puzzle row (about 29% D1, about 9% D7), not the 22%/4% pooled median.
- A daily-puzzle loop structurally favors D7/D30 over D1, because the reason to return is the new daily panela. Track "days played in first 14" and the share of players with 7+ cumulative days as leading indicators. Duolingo's "7-day streak = 2.4x next-day return" suggests day 7 is the key threshold.

### Gaps
- No Brazil-specific D30 for puzzle/casual from 2025-2026 was found (AppsFlyer's table omits D30).
- No organic-only benchmarks were found.
- No published benchmarks were found for games with zero ads and zero IAP.

## 7. Synthesis: concrete design patterns to adopt for Panela do Quiabo (and what to avoid)

### Takeaway
Build a "kind streak":
- unlocks driven by cumulative days that never reset, with a cosmetic, purely positive consecutive streak on top;
- freezes earned by play, plus a repair window;
- deterministic silhouette reveals with visible progress;
- earned cosmetics that show on the share card and in Galera mode;
- opt-in, sparse, guilt-free notifications.

This captures most of the measured lift (easy daily unit, flexibility, milestones) while staying inside the ECA Digital, DSA and ICO guidance for minors.

### Cited Findings
- Easy daily unit beats a demanding one: +3.3% D14 and +19% more new learners on a streak. — [Duolingo](https://blog.duolingo.com/improving-the-streak)
- Flexibility helps: freeze cap +0.38% DAU; weekend protection +4% week-later return (2017). — [Duolingo 2022](https://blog.duolingo.com/how-duolingo-streak-builds-habit); [Duolingo 2017](https://blog.duolingo.com/how-streaks-keep-duolingo-learners-committed-to-their-language-goals)
- Cumulative stamps that never reset (Pokémon GO), and restores earned at milestones that don't count toward rewards (Google Play Games). — [Bulbapedia](https://bulbapedia.bulbagarden.net/wiki/Research_Breakthrough); [Google Play Help](https://support.google.com/googleplay/answer/16562031)
- Broken streaks depress engagement, and less so when repairable. — [Silverman & Barasch (2023)](https://www.colorado.edu/business/faculty-research/2023/04/19/or-track-how-broken-streaks-affect-consumer-decisions)
- Milestone celebration +1.7% D7; endowed progress 34% vs 19%. — [Duolingo 2022](https://blog.duolingo.com/how-duolingo-streak-builds-habit); [Nunes & Drèze](https://msbfile03.usc.edu/digitalmeasures/jnunes/intellcont/Endowed%20Progress%20Effect-1.pdf)
- Archive play excluded from streaks (NYT). — [NYT Help Center](https://thenewyorktimeshelpcenter.helpjuice.com/24611727334932-Wordle)
- Legal guardrails: Art. 8 IV, 17 §4 II, 18 §2 and 20 of Lei 15.211/2025; DSA streaks off by default. — [Planalto](https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2025/lei/L15211.htm); [European Commission](https://digital-strategy.ec.europa.eu/en/library/commission-publishes-guidelines-protection-minors)

### Inferences
Proposed patterns. These are design recommendations derived from the findings above, not tested results.
1. **Two counters.**
   - "Dias de Panela" counts a day when the Panela do Dia attempt is played. It is cumulative, never resets, and drives all unlocks.
   - "Sequência" is a consecutive-day flame, decorative only, shown only while active. The best streak is kept forever.
2. **Unlock ladder on Dias de Panela (example).**
   - Day 1: instant starter outfit, so nobody is "default".
   - Day 3: first pot skin for Panela Livre.
   - Day 5: reveal silhouette character #1.
   - Day 7: share-card frame.
   - Day 14: outfit set.
   - Day 20: reveal character #2.
   - Day 30: title.
   - Then 50, 75, 100 and 365 days as rare, prestige items such as a golden-shoe title.
   - Show the next 1-2 rewards and their progress bars, which uses endowed progress.
3. **Dia de Pantufa (freeze), named for Maxixe Pantufa.** Earn one per 7 Dias de Panela, hold at most 2, applied automatically. Optionally add a 7-day repair window: "jogue 2 panelas hoje para remendar a sequência". It is never bought and never offered as a paid shortcut later.
4. **Break handling.** Celebrate what remains ("Você já tem 23 Dias de Panela e 4 roupas!"). Never show "perdeu", red zeros, or crying characters. Any notification after a break should be invitational, or better, absent.
5. **Silhouettes.** Two shoe-shaped silhouettes in a Caderneta from day 1, each with a deterministic challenge and progress bar. Reveal with an animation plus a dedicated share card. TikTok runs silhouette teaser videos without answers. Add the next "???" slot when a character is revealed.
6. **Visibility and status.**
   - The equipped outfit and earned frame/title appear on the Panela do Dia share card.
   - Each player's equipped character shows on their turn in Panela da Galera.
   - The share card should show total Dias de Panela rather than a fragile streak number.
7. **Themes without FOMO.** Themed outfits earned on a theme's days remain earnable whenever the theme returns. No countdowns or "last chance".
8. **Daily integrity.** Keep one counted attempt. If an archive or practice mode of past panelas is added, it never counts toward Dias de Panela or the streak (NYT rule). It can feed a separate "explorer" collection.
9. **Notifications and controls.**
   - Off by default, or one opt-in reminder at a fixed hour, with neutral copy.
   - A settings toggle to hide streak UI.
   - A gentle break prompt after long Panela Livre sessions.
   - No reminders at night for the child audience. The specific hour is a product choice, not evidence-based.
10. **Measure.** Report D1/D7/D30 by acquisition source; % of players reaching 7 cumulative days; % reaching each silhouette; reveal-card shares; and whether break-handling copy changes return rates after a missed day.

Avoid: escalating login calendars that reset to day 1; random or "mystery box" rewards (even free ones); time-limited exclusives; guilt or sad-character notifications; ranking children by streak length publicly; any future paid freeze or streak repair.

### Gaps
- None of these combined patterns has been tested on a child or Brazilian audience. The unlock thresholds (5, 20, 30 days and so on) are illustrative, not evidence-based, and should be A/B tested or at least checked against the project's actual D7/D30 curve once the game is live on the Play Store.
