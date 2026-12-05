# Web-to-app funnel for Panela do Quiabo (daily mode on web, endless and multiplayer modes in a free Android app), Brazil, December 2026

Research date: 2026-12-04. Every claim has an inline source. Dates are flagged where the source is old. Vendor benchmark figures (Branch, AppsFlyer, u2l.ai and similar) come from companies that sell deep-link tools, so read them as optimistic.

---

## 1. Products that gate features behind their app: how users reacted, and what separates good gating from bad

### Takeaway
The gates that caused backlash had one thing in common: they blocked the content the person came for (Reddit 2026, the Google+ interstitial in 2015, e-commerce install ads that covered "Add to Cart"). Gates that work leave the core free and complete on the web and present the app as extra value. That is the Panela plan: the daily panela stays fully playable on the web, and the app prompt appears only when someone taps an extra mode. The two rules that matter most are "no dead ends" and "the person tapped first".

### Cited Findings
**Bad gating (blocking the core experience)**
- **Reddit (May 2026):** Reddit confirmed a test that makes frequent logged-out mobile users download the app to keep using the site, through a pop-up that cannot be dismissed. Reddit described it as a test for a small group — [MacRumors, 2026-05-11](https://macrumors.com/2026/05/11/reddit-starts-blocking-mobile-website/); [gHacks, 2026-05-13](https://www.ghacks.net/2026/05/13/reddit-tests-forcing-logged-out-mobile-users-into-app-with-non-dismissible-pop-up/)
- **Reddit backlash:** users in r/help and r/bugs complained about losing anonymous browsing and threatened to leave. One user wrote "This is a website. I do not want to use an app to view your website." Users shared workarounds (clearing cookies, incognito mode, desktop mode, old.reddit.com) — [WebProNews](https://www.webpronews.com/reddits-aggressive-app-push-locks-mobile-browsers-sparking-user-backlash-and-workaround-wars/); [IBTimes UK](https://www.ibtimes.co.uk/reddit-mobile-website-block-user-backlash-1796211); [Futurism](https://futurism.com/future-society/reddit-breaks-mobile-website-download-app)
- **Reddit, later:** by 2026-05-22 a "view in app" banner was reportedly appearing on every page load for a growing number of users. It was unclear whether this was a bug — [PiunikaWeb, 2026-05-22](https://piunikaweb.com/2026/05/22/reddit-view-in-app-banner-every-page/)
- **Google+ (2015, old but still the clearest controlled data point):** on Google's own full-page app interstitial, 69% of visits abandoned the page and 9% tapped "Get App". After the interstitial was replaced by a Smart App Banner, 1-day active users on the mobile site rose 17%, while iOS app installs were "mostly unaffected (-2%)" — [Google Search Central blog, July 2015](https://developers.google.com/search/blog/2015/07/google-case-study-on-app-download-interstitials)
- **Google Search guidance (current page):** full-page overlays and intrusive promotional dialogs, app install prompts included, are treated as intrusive. Dialogs are acceptable "when users can reach the content without being interrupted". Google recommends banners "that take up only a small fraction of the screen" and says "Don't obscure the entire page with interstitials." — [Google Search Central: avoid intrusive interstitials](https://developers.google.com/search/docs/appearance/avoid-intrusive-interstitials)
- **Baymard Institute (2019, e-commerce):** 53% of mobile sites tested showed an "Install App" ad. The ads covered Add-to-Cart buttons, filters and exit links, shrank the visible page, persisted or came back after being dismissed, and directly caused some abandonments. Recommendations: never cover key controls, show the ad only on selected pages, remove it after navigation or a set time, and offer an incentive for installing — [Baymard, 2019-08-20](https://baymard.com/blog/deemphasize-install-app-ads)

**Softer or value-first approaches**
- **Duolingo:** a 2025-era funnel teardown found that after onboarding or a trial lesson on the web, Duolingo does not push users toward the app (no QR code, email or in-app nudge). The host suggested this is deliberate, based on tests showing many users prefer to stay on the web. Web payments also avoid the stores' cut of up to 30% (podcast analysis, not internal data) — [Paddle "Fix That Funnel": Duolingo](https://www.paddle.com/studios/shows/fix-that-funnel/duolingo)
- **NYT Games:** the app is free to download, with daily puzzles free, including "the original Wordle". Subscribers get the full experience plus an archive of more than 10,000 past puzzles. Reviewers complain about paywalls and about a free-trial offer as the first screen after install — [NYT Games on the App Store](https://apps.apple.com/app/id307569751); [Google Play listing](https://play.google.com/store/apps/eventdetails/4829417323670201849)
- **Lichess:** the mobile app is "free for everyone", with all features unlocked and no ads or tracking. It is open source (Flutter) and funded by donations. Web and app have parity, so there is no gating at all — [lichess.org/app](https://lichess.org/app); [lichess.org/about](https://lichess.org/about); [lichess.org/source](https://lichess.org/source)
- **Contexto (viral web word game):** the App Store has many apps using the "Contexto" name from unrelated developers ("Contexto - The Original Game" by Two4Tea, "Contexto - Word Guess", "Contexto - AI Word Guess", "Contexto: Official"). The only Android listing found is described as the official Contexto Me app (3.5 stars, 1.6K reviews, 100K downloads), hosted on a university subdomain — [Apple listings via search](https://apps.apple.com/us/app/-/id1636455908); [contexto-me.app.ufrj.br](https://contexto-me.app.ufrj.br/ar)

### Inferences
- The Panela plan is structurally on the "good" side: the daily panela (the reason people arrive from WhatsApp and TikTok) is never blocked. The gate appears only after a deliberate tap on "Infinito" or "Galera". That fits Google's rule that dialogs are fine when the main content stays reachable. Avoid Reddit-style triggers: never open the app modal on page load, after a timer, or on top of the daily result or share card.
- No dead ends: the preview modal needs an obvious close control ("Voltar pro desafio do dia") as large as the CTA. After closing, the person should land exactly where they were.
- Show the gate at most once per session as a full modal. After that, a tap on the locked button can open a smaller sheet or go straight to the store. Keep a small, dismissible, non-sticky "Baixe o app" link on the end-of-game screen, which is where Baymard suggests placing such promos (its parallel is the order-confirmation page).
- The Google+ data suggests full-screen app promotion costs web engagement without adding installs. For Panela, the web daily mode is the acquisition engine (share cards, challenge links), so protecting it matters more than squeezing out extra installs.
- Contexto shows that viral web games attract same-name clone apps. Publishing an official "Panela do Quiabo" app early, and linking to it from the site, helps players find the real one.

### Gaps
- No primary sources were fetched for Instagram, Pinterest, Spotify, TikTok web, Chess.com, Termo or Wordle-on-web gating. The store listings found do not confirm whether Wordle is free on the web. No public conversion data on feature-gated web-to-app funnels for games was found.

---

## 2. Conversion benchmarks: web visitor to store page to install, smart banners and interstitials, and what raises the install rate

### Takeaway
Across all web visitors, typical rates are about 1-3% tapping an app banner and roughly 0.5-5% ending up installed. Click-to-install, once someone reaches the store, is about 15-35% in vendor data. A tap on a locked mode is a much higher-intent moment than a passive banner, so Panela should beat the passive-banner numbers. App size, the Play listing (screenshots, rating, video) and a credible "free, no ads" claim are the main levers. Size matters more in Brazil than in the global average.

### Cited Findings
**Funnel benchmarks (vendor-heavy, inconsistent denominators)**
- Typical smart-banner tap rate is 1-3% of mobile web sessions. End-to-end visitor-to-installer rate is 0.5-2% from a native banner alone, and 8-15% for sites running a "full web-to-app conversion program" (2026 vendor guide) — [u2l.ai smart banner guide, 2026](https://u2l.ai/blog/smart-app-banner-guide); [u2l.ai web-to-app playbook, 2026](https://u2l.ai/blog/web-to-app-conversion)
- A 2026 guide cites Adjust/Botsi figures of 2-5% of mobile web visitors converting web-to-app (secondary citation) — [u2l.ai](https://u2l.ai/blog/web-to-app-conversion)
- Branch: in a test of more than 12 million app links, 15.5% of app-banner clicks resulted in an install — [Branch blog](https://www.branch.io/resources/blog/how-to-use-smart-banners-to-increase-app-downloads/)
- Branch click-to-install study (more than 10M installs): basic smart banners converted 17.25% of clicks to installs, and Branch "Journeys" banners about 35-38%. The study gives the Journeys figure inconsistently, as 34.87% in the text and 37.84% in the chart — [Branch click-to-install study](https://blog.branch.io/the-click-to-install-benchmark-study-of-over-10-million-app-installs/)
- An independent practitioner case: a banner on a search-results page converted 1% of viewers to installs, up from 0.2% in an earlier attempt. The author concluded web users were "not a cheaper source" than paid app acquisition, given the low conversion — [Mary Knight, Medium](https://mary-knight.medium.com/web-to-app-conversion-funnel-5f5dab7d1a96)
- A guide that references AppsFlyer cites 25-35% click-to-install and 20-40% CVR. The sourcing is unclear and the figures are far above the others — [copyprogramming.com](https://copyprogramming.com/howto/smart-app-banner-install-attribution-in-app-store-connect-app-analytics)
- Google+ (2015): 9% of interstitial visits tapped "Get App", and replacing the interstitial with a banner barely changed installs (-2%) — [Google, 2015](https://developers.google.com/search/blog/2015/07/google-case-study-on-app-download-interstitials)

**What raises the install rate**
- **App size (old, correlational):** Google found that for apps under 100 MB, every 6 MB added to an APK is associated with about a 1% drop in install conversion. In India and Brazil, cutting 10 MB was associated with about a 2.5% lift in install conversion (Google Play, 2017) — [Google Play Apps & Games, "Shrinking APKs, growing installs"](https://medium.com/googleplaydev/shrinking-apks-growing-installs-5d3fcba23ce2); restated in [Android Developers: game size](https://developer.android.com/games/optimize/game-size). One developer's before-and-after test (99 MB down to 57 MB) did not reproduce the effect: conversion changed by -0.38% relative — [Martin Mazanec, Medium](https://medium.com/@martinmazanec/shrinked-app-size-by-42mb-was-it-worth-it-ac34f76b14c7)
- **Incentives:** Baymard recommends incentivizing installs (for example a first-order discount or credit) rather than relying on disruptive overlays — [Baymard, 2019](https://baymard.com/blog/deemphasize-install-app-ads)
- **No-ads signal on Play:** apps that declare ads show a "Contains ads" label on the store listing, visible to all users. Google may verify the declaration and add the label itself. Cross-promoting your own apps does not count as ads — [Play Console Help: ads declaration](https://support.google.com/googleplay/android-developer/answer/9859455?hl=en). A listing without that label backs up a "sem anúncios" claim made on the web.
- **Tailored listings:** Play allows up to 50 custom store listings, each with its own name, icon, description and graphics, reachable through a `&listing=` URL parameter. Store listing experiments can A/B test both default and custom listings — [Play Console custom store listings](https://play.google.com/console/about/customstorelistings/); [Play Console Help 9867158](https://support.google.com/googleplay/android-developer/answer/9867158?hl=en)

### Inferences
- Expected order of magnitude for Panela (an estimate, not a benchmark): if X% of web players tap Infinito or Galera, maybe 20-40% of those tap the Play CTA after a good preview, and 15-35% of store visitors install. Taking the middle of those ranges, about 5-10% of people who tap a locked mode end up installed. As a share of all web visitors, it will look like the 0.5-3% range above. Measure it before believing any number.
- Trimming the APK matters in Brazil. A light Android app (a native wrapper or Trusted Web Activity around the existing web game, see section 3) can be a few MB, which is a direct selling point: "App leve, menos de X MB".
- The preview video should show the extra modes in action (endless chain reactions, 2-4 friends passing one phone), not the store listing. The Play listing should then repeat the same promise in its first two screenshots and its promo video, so the message carries through from the web page to the store.
- "De graça e sem propagandas" is a strong differentiator because Brazilian mobile games are associated with heavy ads. It must be literally true (no ad SDK, ads declaration set to No), or the "Contains ads" label will contradict it.

### Gaps
- No Brazil-specific or game-specific web-to-app benchmark was found. No independent study of whether a preview video in a web modal raises installs was found (Play listing video effects were not researched). No source quantified "free, no ads" claims as a conversion lever. Social proof (rating stars) on the web CTA has no data here either, and a new app will have few ratings at launch anyway.

---

## 3. Technical: store links, intent links, App Links, Install Referrer, deferred deep linking without paid SDKs, platform detection, iPhone, Play Instant status, PWA

### Takeaway
Everything needed is free and first-party:
- a `https://play.google.com/store/apps/details?id=...` link with a `referrer` (and UTM) parameter;
- the Play Install Referrer API, which carries the challenge (day, score to beat) through the install and is readable for 90 days;
- Android App Links (an `assetlinks.json` file on the site) so challenge links open the app when it is installed;
- `navigator.getInstalledRelatedApps()` so the web page can switch "Baixar" to "Abrir no app".

Firebase Dynamic Links is dead (August 2025) and Google Play Instant is dead (December 2025). Biggest practical risk: TikTok's in-app browser does not reliably hand off intents.

### Cited Findings
**Store links**
- Official store-listing link format: `https://play.google.com/store/apps/details?id=<package_name>`. Inside an Android app, open that URL with `setPackage("com.android.vending")` so it goes straight to the Play Store app — [Android Developers: Linking to Google Play](https://developer.android.com/distribute/marketing-tools/linking-to-google-play)
- Custom store listing link: `https://play.google.com/store/apps/details?id=[packageName]&listing=[parameter]`. The parameter accepts lowercase alphanumerics and `. - _ ~` — [Play Console custom store listings](https://play.google.com/console/about/customstorelistings/)
- Play Console reports break acquisition down by `utm_source` and `utm_campaign` "URL parameter in deep links to your store listing". UTM-tagged visits are reported as "Tracked channels (UTM)" — [Play Console Help: acquisition](https://support.google.com/googleplay/android-developer/answer/6263332?hl=en)

**Chrome intent URLs (opening the app from a web page)**
- Syntax: `intent://HOST/PATH#Intent;scheme=SCHEME;package=PACKAGE;S.browser_fallback_url=[percent-encoded URL];end`. When the intent cannot be resolved, Chrome redirects to `browser_fallback_url`, and strips that parameter before the app receives the intent. Chrome will not launch an app from a JavaScript timer without a user gesture, nor from a redirect off a typed URL. Only activities with the `BROWSABLE` category can be launched this way — [Chrome Developers: Android Intents with Chrome](https://developer.chrome.com/docs/android/intents)

**Android App Links (challenge links open the app if installed)**
- With `android:autoVerify="true"` on an intent filter (`VIEW`, `BROWSABLE` + `DEFAULT`, http/https), Android checks `https://<hostname>/.well-known/assetlinks.json` for each host. On Android 11 and lower, every host in the manifest must verify — [Android Developers: verify App Links](https://developer.android.com/training/app-links/verify-android-applinks)
- Android 15+ re-verifies in the background, and changes to `assetlinks.json` can take up to 7 days to reach devices. Android 14 and lower only pick up changes on install or update — [same page](https://developer.android.com/training/app-links/verify-android-applinks)
- Apps can ask users to approve domains manually through `ACTION_APP_OPEN_BY_DEFAULT_SETTINGS`. Only one app per device can own a domain — [same page](https://developer.android.com/training/app-links/verify-android-applinks)

**Detecting from the web whether the app is installed**
- `navigator.getInstalledRelatedApps()` returns the installed related apps (with version) when the web manifest lists `related_applications` with `platform: "play"` and the package ID, and the app's Digital Asset Links verify the site. Supported on Android in Chrome 80+ — [Chrome Developers: getInstalledRelatedApps](https://developer.chrome.com/docs/capabilities/get-installed-related-apps); [MDN](https://developer.mozilla.org/docs/Web/API/Navigator/getInstalledRelatedApps)

**Play Install Referrer API (deferred deep link without a paid SDK)**
- Library `com.android.installreferrer:installreferrer:2.2`. It returns the install referrer string, the referrer click timestamp, the install-begin timestamp, and a Play Instant flag. "The install referrer information is available for 90 days and doesn't change unless the app is reinstalled". Google advises calling it only once, on first run — [Android Developers: Play Install Referrer Library](https://developer.android.com/google/play/installreferrer/library)
- Firebase Dynamic Links was sunset on 2025-08-25, and existing links stopped working. Google points to App Links (and iOS Universal Links) for routing, and to third-party vendors for deferred deep linking — [Firebase Dynamic Links FAQ](https://firebase.google.com/support/dynamic-links-faq/)

**Google Play Instant status**
- "Starting December 2025, Instant Apps cannot be published through Google Play, and all Google Play services Instant APIs will no longer work." Google cited low usage and engagement and points developers to deep links into the regular app — [Android Developers: Instant apps](https://developer.android.com/topic/google-play-instant); [Android Authority](https://androidauthority.com/google-killing-android-instant-apps-3567211); [TalkAndroid](https://www.talkandroid.com/509234-google-ends-instant-apps/)

**In-app browsers (where WhatsApp and TikTok traffic lands)**
- Android test matrix (updated 2024-11-07): intent-link escape to the default browser works from Telegram, Facebook, Instagram, Messenger, Threads and Line, is "not dependable" from TikTok, and does not work from WeChat. Snapchat, Gmail, YouTube and Google Search open links in the default browser or a tab view. WhatsApp was not tested — [inapp-debugger (GitHub)](https://github.com/shalanah/inapp-debugger)
- WhatsApp Android: a 2025 beta in-app browser lets only certain eligible (HTTPS business) links open inside WhatsApp "instead of switching to Chrome or Samsung Internet". That implies the default is to hand links to the external browser. No full rollout was confirmed. Later reports (October 2026) describe an optional in-app browser for all links on iPhone — [WABetaInfo](https://wabetainfo.com/whatsapp-beta-for-android-2-25-14-10-whats-new/); [MacRumors, 2026-10-21](https://macrumors.com/2026/10/21/whatsapp-developing-browser-for-chat-links)
- TikTok on Android opens links in its own webview and, per a link-tool vendor, ignores the system default for in-app link opening — [Linkly support](https://linklyhq.com/support/tiktok-open-links-in-app)

**PWA install and TWA as alternatives**
- Chrome fires `beforeinstallprompt` only when the site meets installability criteria: HTTPS, a manifest with name or short_name, 192 and 512 px icons, `start_url`, a standalone/fullscreen/minimal-ui display, and `prefer_related_applications` absent or false. It also requires at least one tap and about 30 s on the page. If the event does not fire, "there is no other way" to trigger the browser's install prompt — [web.dev: install criteria](https://web.dev/articles/install-criteria); [web.dev: installation prompt](https://web.dev/learn/pwa/installation-prompt)
- Bubblewrap wraps a PWA into an Android App Bundle that launches the PWA as a Trusted Web Activity, ready for Play publishing. It no longer generates the Digital Asset Links file for you (use its `fingerprint` command) — [Google codelab: Adding your PWA to Google Play](https://developers.google.com/codelabs/pwa-in-play); [Chrome Developers: What's new in Web in Play](https://developer.chrome.com/docs/android/trusted-web-activity/whats-new?hl=pt-br) (some of these pages date from 2020)

### Inferences
**Recommended free stack for Panela**
1. **Store link from the gate:**
   `https://play.google.com/store/apps/details?id=<pkg>&listing=<custom>&referrer=<urlencoded "utm_source=web&utm_medium=gate&utm_campaign=infinito|galera&d=YYYY-MM-DD&alvo=1234">`
   On first run the app reads the referrer once and, if `d`/`alvo` are present, opens directly with "Bata 1234 no desafio de hoje" (or straight into the mode tapped). Test the encoding on a real device: Google's docs show `referrer` as a pass-through query parameter, but the exact handling of UTM keys inside it was not verified here.
2. **Intent URL fallback:** from Chrome, a button can use an `intent://` URL with `package=<pkg>` and `S.browser_fallback_url=<the Play URL above>`, so installed users jump into the app and others land on the store. This needs a real tap (the user gesture is already there).
3. **App Links:** serve `/.well-known/assetlinks.json` from `quiabo-mocassim.pages.dev` (or a custom domain; a custom domain is safer long-term because you cannot move a `pages.dev` host). Add `autoVerify` intent filters only for the paths the app can handle. If the app does not have the daily mode, do not claim the daily challenge paths, or WhatsApp challenge links will open an app that cannot show the challenge. If the app does include the daily panela, claim those paths and keep the "one counted attempt" rule consistent across web and app, for example by keying the attempt to the date and the device.
4. **Installed detection:** add `related_applications` to the web manifest, call `getInstalledRelatedApps()`, and if the app is present, change the locked buttons to "Abrir no app".
5. **Platform detection:** "Android" in the user agent shows the Play CTA. iPhone/iPad shows an iOS-specific card. Anything else (desktop) shows a QR code or "Abra no celular Android". If the page is inside TikTok's webview, intent escape is unreliable: show the Play link plus a hint like "Abra no navegador (⋮ > Abrir no Chrome)" as a secondary path.

**iPhone users**
Options, from least to most effort:
- (a) a friendly "Ainda não tem app pra iPhone. Enquanto isso, jogue o desafio do dia aqui" with no data collection;
- (b) let iPhone users play the endless mode on the web, which removes the unfairness but weakens the Android incentive;
- (c) an iOS "avise-me" waitlist.

A waitlist means collecting contact data, possibly from minors, which brings privacy obligations. Option (a), or (a) plus a count of how many iPhone users tapped the locked mode (aggregate, no identifiers), is the lowest-risk way to size iOS demand.

**PWA vs Play app**
- A PWA install prompt is not a substitute for the Play app: it only fires in Chrome-like browsers that meet the criteria, not reliably inside TikTok or WhatsApp webviews.
- A TWA lets the Play app reuse the existing web game code with a tiny APK, a natural fit for a web-first game.
- One caveat for TWA-only exclusives: those modes still exist in web code that someone could reach from the browser, so "app-only" depends on server or URL gating, not on technical impossibility.
- Setting `prefer_related_applications: true` suppresses the PWA prompt in favor of the Play app.

### Gaps
- WhatsApp Android's default link-open behavior in late 2026 was not confirmed by an official source. The inference (external browser by default) comes from beta reports.
- Not verified:
  - whether Cloudflare Pages serves `/.well-known/` files with `application/json` and no redirects (may need a `_headers` file);
  - whether Play policy has issues with TWA apps whose features are unlocked only in the app;
  - Chrome's user-agent reduction details for Android detection.
- No first-party Google page was found that documents the exact `referrer=` encoding for the store-listing URL (only for the deprecated Instant launch and in Play Console UTM docs).

---

## 4. Market facts: Android vs iOS in Brazil, devices and storage, data costs, reluctance to install apps

### Takeaway
About 3 in 4 Brazilian mobile web users are on Android (StatCounter, mid-to-late 2026), so an Android-only app reaches most players, and roughly 1 in 4 lands on the iPhone fallback. Storage is a real barrier:
- 42% of Brazilians have given up on installing an app for lack of memory (51% in classes D/E, 48% among 16-29s);
- games are the first category people uninstall;
- most low-income users reach the internet only by phone, mostly on prepaid plans.

"Lightweight" and "no ads" therefore matter more in Brazil than in richer markets.

### Cited Findings
**OS share**
- StatCounter Brazil, mobile only: Android 77.59% / iOS 22.41% (July 2026), 75.45% / 24.54% (August 2026), 79.23% / 20.76% (September 2026). Mobile + tablet (July 2026): Android 77.5% / iOS 22.49% — [StatCounter: mobile OS share, Brazil](https://gs.statcounter.com/os-market-share/mobile/brazil); [mobile+tablet](https://gs.statcounter.com/os-market-share/mobile-tablet/brazil). These figures were read via search snippets across several monthly snapshots; check the live page for the latest month.

**Storage and reluctance to install** (DialMyApp survey run by Mobile Time / Opinion Box; 1,176 smartphone owners aged 16+; fieldwork March 2024; margin of error 2.8 pp)
- 44% need to remove apps to install new ones (10% always, 34% sometimes). 50% removed an app to install another in the past 12 months: A/B 45%, C 48%, D/E 57% — [Mobile Time, 2024-05-15](https://www.mobiletime.com.br/noticias/15/05/2024/44-dos-brasileiros-removem-apps-para-baixar-outros)
- 42% have given up on downloading an app because of lack of memory: women 45%, men 38%; ages 16-29 48%, 30-49 44%, 50+ 35%; A/B 33%, C 41%, D/E 51% — [same](https://www.mobiletime.com.br/noticias/15/05/2024/44-dos-brasileiros-removem-apps-para-baixar-outros)
- Categories most likely to be uninstalled: games 77%, newspapers/magazines 57%, shopping 39% — [same](https://www.mobiletime.com.br/noticias/15/05/2024/44-dos-brasileiros-removem-apps-para-baixar-outros)
- Other surveys:
  - 34% remove apps for lack of space, and 33% because of too many notifications ("Mapa do Engajamento em Apps no Brasil") — [Mundo do Marketing](https://mundodomarketing.com.br/o-brasil-dos-apps-como-consumidores-navegam-engajam-e-respondem-as-marcas-no-ambiente-digital)
  - 60% use only a third of their installed apps, and 70% want fewer apps that do more (Consumoteca for 99, 2026) — [Canaltech](https://canaltech.com.br/apps/o-brasileiro-cansou-de-baixar-aplicativos-veja-o-que-revela-a-pesquisa/); [ABC da Comunicação](https://www.abcdacomunicacao.com.br/brasileiros-usam-apenas-um-de-cada-tres-dos-aplicativos-instalados-no-celular-revela-pesquisa/)
- AppsFlyer data, reported secondhand: 49% of Brazilians uninstall an app within 24 hours of downloading it (primary report not fetched) — via [Mobile Time](https://www.mobiletime.com.br/?p=790799) / search summary
- App size and conversion: in India and Brazil, a 10 MB reduction was associated with about a 2.5% install-conversion lift (Google, 2017) — [Google Play Apps & Games](https://medium.com/googleplaydev/shrinking-apks-growing-installs-5d3fcba23ce2)

**Connectivity and data costs**
- TIC Domicílios 2024: 60% of internet users went online only through a mobile phone; in classes D/E, 86% did. 57% of phone owners have prepaid plans (69% in D/E) — [Convergência Digital](https://convergenciadigital.com.br/mercado/tic-domicilios-desigualdade-no-acesso-a-internet-cai-mas-lacunas-entre-as-classes-e-gritante/); [Teletime](https://teletime.com.br/31/10/2024/tic-domicilios-em-20-anos-brasil-da-grande-salto-na-universalizacao-da-internet/); [CETIC.br TIC Domicílios 2024 summary](https://cetic.br/media/docs/publicacoes/2/20250512115624/tic_domicilios_2024_resumo_executivo.pdf)
- TIC Domicílios 2025 executive summary: 65% phone-only overall (no D/E breakdown in the result) — [CETIC.br 2025 summary](https://www.cetic.br/media/docs/publicacoes/2/pt-br/20260511173151/tic_domicilios_2025_resumoexecutivo%20pt.pdf)
- Claro, TIM and Vivo still offer zero-rated (free-data) WhatsApp, including on prepaid plans. The operators treat it as promotional and are reviewing or cutting it (Vivo: "gradual" phase-out) — [InfoMoney](https://www.infomoney.com.br/?p=2182790); [Teletime, 2025-02-06](https://teletime.com.br/06/02/2025/metade-dos-brasileiros-trocaria-de-operadora-para-nao-perder-whatsapp-ilimitado/); [Canaltech](https://canaltech.com.br/telecom/operadoras-estudam-acabar-whatsapp-redes-sociais-gratuitos-267271/)

**Devices (low-quality sources)**
- Samsung leads Brazil. Estimates are about 33.8% (StatCounter via Accio) or 40% in 2025 (survey via Olhar Digital). The Galaxy A mid-range line is Samsung's best seller, and 128 GB models dominate retail lists — [Olhar Digital, 2025-07-03](https://olhardigital.com.br/2025/07/03/pro/samsung-amplia-lideranca-nas-vendas-de-celulares-no-brasil/); [pt.accio.com](https://pt.accio.com/business/celulares-mais-vendidos-do-brasil); [Hardware.com.br](https://www.hardware.com.br/?p=353116)

### Inferences
- About 75-79% of mobile visitors can install the app. With 21-25% on iPhone, the iPhone fallback screen will be seen often and must feel friendly, not like a punishment.
- The data cost of a challenge link opened from WhatsApp is not covered by WhatsApp zero-rating: the browser page and the Play download use the user's data allowance. A small APK, plus "baixe no Wi-Fi" or showing the size ("só X MB"), lowers friction for prepaid D/E users, who are the ones most likely to have hit storage limits.
- Games are the first category Brazilians uninstall, so the app's value (endless, Galera, saved progress) needs to show up in the first session, and notifications must be few. Too many notifications is a top uninstall reason.
- Teens (16-29 in the survey) are the most storage-constrained age group (48% gave up on an install). Many kids use hand-me-down phones; a tiny app is part of the pitch.

### Gaps
- No 2025-2026 update of the DialMyApp storage survey was found. Under-16 behavior is not covered (the sample is 16+). No authoritative Counterpoint/IDC model-level sales data for Brazil 2025-2026 was retrieved. No current per-GB prepaid price data was retrieved.

---

## 5. Messaging: pt-BR CTA wording for kids, teens and parents; showing extra value instead of blocking; Google Play policy on "sem anúncios" claims and store links

### Takeaway
Present the app as a gift ("o modo Infinito mora no app"), not a wall ("bloqueado"). Lead with what you get (modes, saved records, playing with friends on one phone), then add "grátis, sem propaganda, leve" as reassurance, which also speaks to parents. On Google Play itself, "Free" and "No ads" must not appear in the app title, icon or developer name. A truthful "sem anúncios" works best as a fact in the description and is backed by the absence of the "Contains ads" label. On your own website, there is no Play rule against linking to the store or saying "grátis e sem propaganda", as long as it is true.

### Cited Findings
- Play Metadata policy: no text or image in the app title, icon or developer name that indicates store performance or ranking, or "price or promotional information". Emojis and repeated special characters are not allowed there. Title limit: 30 characters. "#1" and "Best of Play" are prohibited examples. "free for limited time only" is a prohibited promotional example. Unattributed or anonymous user testimonials are not allowed in the description — [Play Console Help: Metadata policy](https://support.google.com/googleplay/android-developer/answer/9898842?hl=en)
- Play store listing best practices: words like "Free" and "No Ads" promote deals and do not belong in app titles or developer names. In descriptions, avoid promotional offers (like "free" or "discount") and claims about store performance — [Play Console Help: Best practices for your store listing](https://support.google.com/googleplay/android-developer/answer/13393723?hl=en); background in [Android Developers Blog, April 2021](https://android-developers.googleblog.com/2021/04/updated-guidance-to-improve-your-app.html)
- "Contains ads" label: shown on the listing when the developer declares ads. Google may verify and show it anyway. Promoting your own apps does not count as ads — [Play Console Help 9859455](https://support.google.com/googleplay/android-developer/answer/9859455?hl=en)
- Families policy: if children are among the target audience, the Families requirements apply (non-compliance can lead to removal):
  - disclosure of any personal data collected from children, including through SDKs (device data, Android ID and so on);
  - an accurate privacy policy;
  - only SDKs self-certified for child-directed use;
  - a neutral age screen for mixed-audience apps that serve ads.
  
  — [Play Console Help: Families policy](https://support.google.com/googleplay/android-developer/answer/9893335?hl=en); [Families Self-Certified Ads SDK Policy](https://support.google.com/googleplay/android-developer/answer/12918983)
- Baymard recommends incentives over interruption ("offer a reward for installing") — [Baymard, 2019](https://baymard.com/blog/deemphasize-install-app-ads)
- Lichess's app pitch is three plain promises: free for everyone, all features unlocked, no ads or tracking — [lichess.org/app](https://lichess.org/app)

### Inferences
**Copy draft for the locked-mode modal** (gender-neutral, no double meanings, in line with the project's wording rules)
- Title: "Modo Infinito é no app 🍲" / "Panela da Galera é no app"
- Preview video, 6-10 s, muted autoplay, looping, captioned. Show the mode itself, with no answers and no daily-panela spoilers (in line with the project's video rule).
- Value line: "Jogue sem parar, bata seu recorde e chame a galera no mesmo celular."
- Reassurance chips: "Grátis" · "Sem propaganda" · "Leve: X MB"
- Primary button: "Baixar no Google Play" (official badge)
- Secondary button, the same size as the primary or only slightly smaller: "Agora não, voltar pro desafio"
- iPhone variant: "Ainda não tem app pra iPhone 😕 O desafio do dia continua aqui de graça." Button: "Voltar pro desafio"

**Wording rules**
- Avoid "bloqueado", "exclusivo", cadeado-as-punishment and "você precisa baixar". Prefer "mora no app", "tem no app" and "é no app".
- For parents (who often control installs on kids' phones), "Grátis, sem propaganda e sem compras" builds the most trust, but only claim "sem compras" if there are truly no in-app purchases.
- Keep "De graça e sem propagandas" on the web CTA. In the Play listing, keep it out of the title and icon. In the short and full description, say it as a fact ("Sem anúncios. Sem compras no app.") rather than as a promotion. Make sure the ads declaration is "No".
- **Saved records and streaks:** state only what the app really preserves, for example "seu recorde do Infinito fica salvo no celular". Do not promise cross-device sync without accounts.
- **Challenge carry-over (from section 3):** after install, show "Desafio da Ana: bater 1234 hoje" so the first app screen continues the WhatsApp story. If the referrer is empty, fall back to a neutral welcome.
- **Target audience declaration:** if the app's declared target audience includes under-13s, the Families policy applies. The no-ads, no-SDK, no-account design makes compliance easy, but the declaration and the privacy policy still need care.

### Gaps
- No primary research was found on pt-BR CTA wording for children, teens or parents, or on whether "sem anúncios" measurably lifts installs in Brazil.
- Google Play badge usage and brand guidelines (official "Disponível no Google Play" badge rules) were not retrieved.
- The exact current wording of the best-practices page on "free" in descriptions was read via search summary, not fetched in full.

---

## 6. Measuring the funnel without invasive tracking (minors' privacy): UTM, referrer, Play Console reports, store listing experiments

### Takeaway
The whole funnel can be measured with aggregate, identifier-free data:
- the web side counts locked-mode taps, modal views and CTA taps (anonymous counters);
- Play Console reports store visitors, CTR and acquisitions by `utm_source`/`utm_campaign` and by custom listing;
- the app reads the Install Referrer once to restore the challenge, without sending it anywhere.

Store listing experiments and custom listings let you A/B test the store side without any SDK.

### Cited Findings
- Play Console acquisition: UTM source and campaign breakdowns come from `utm_source`/`utm_campaign` in links to your listing. "Tracked channels (UTM)" counts unique users who arrived at the Play Store listing from a UTM-tagged link. "Store listing visitors" excludes people who already have the app on any device. Data uses Pacific Time — [Play Console Help: acquisition reports](https://support.google.com/googleplay/android-developer/answer/6263332?hl=en)
- Per the same help pages (read via search summary; verify in the Console): since July 2026, store listing performance reports focus on intent (clicks), and "Conversion rate" was replaced by click-through rate (store visitors who clicked Install, Open or Pre-register). Completed acquisitions are on the Grow users overview and in the Listing conversion analysis page. The data cannot be accessed programmatically — [Play Console Help 6263332](https://support.google.com/googleplay/android-developer/answer/6263332); [Play Console Help 9859173](https://support.google.com/googleplay/android-developer/answer/9859173?hl=en)
- Custom store listings: up to 50, each with its own `&listing=` URL, targetable by country, URL, search keyword and user state. They are not auto-translated. Store listing experiments run on default and custom listings (Grow users > Store presence > Store listings > Experiment) — [Play Console custom store listings](https://play.google.com/console/about/customstorelistings/); [Play Console Help 9867158](https://support.google.com/googleplay/android-developer/answer/9867158?hl=en); [Play Console Help 9156429](https://support.google.com/googleplay/android-developer/answer/9156429?hl=en)
- Install Referrer: available for 90 days. Call it once on first run — [Android Developers](https://developer.android.com/google/play/installreferrer/library)
- Families policy requires disclosing any data collected from children, including through SDKs (device data, Android ID) — [Play Console Help 9893335](https://support.google.com/googleplay/android-developer/answer/9893335?hl=en)

### Inferences
**Suggested funnel table (all aggregate)**

| Step | Where measured | How |
|---|---|---|
| A. Web daily players | web | cookieless page-view counter, e.g. Cloudflare's built-in analytics on Pages (verify its cookie behavior) |
| B. Taps on Infinito / Galera | web | anonymous event counter, no user ID |
| C. Modal views, video plays, "Agora não" taps | web | same counter |
| D. Play CTA taps | web | same counter; split by `utm_campaign=infinito` / `galera` / `fim_de_jogo` |
| E. Store visitors, CTR, acquisitions | Play Console | per UTM and per custom listing |
| F. First opens carrying a challenge | app | local only, or an anonymous count if the app ever has a backend |

**Ratios to watch:** B/A (curiosity), D/C (modal persuasion), E-acquisitions/D (store conversion), and the iPhone share of B (iOS demand).

**How to use the store tools**
- Use `utm_source=web` with `utm_medium=gate|fim|banner` and `utm_campaign=<mode>` so the Play reports separate the locked-button gate from the end-of-game link. Use a different `utm_source` (e.g. `tiktok_bio`) for direct links from TikTok profiles.
- Run one store listing experiment at a time (for example, first screenshot "Infinito" vs "Galera"), and A/B the web modal text with a simple 50/50 split in local storage, comparing D/C.
- Point gate traffic to a custom listing (for example `&listing=web-gate`) whose first screenshots match the preview video. Then the Play Console "custom listing" rows double as a clean web-gate cohort.

**Privacy for minors**
- No ad IDs, no fingerprinting, no third-party attribution SDKs (also unnecessary since Dynamic Links ended), and no personal data in URLs.
- The challenge parameters (date, score) are not personal data. Avoid putting the challenger's name in the referrer unless it is the nickname already present in the share link.
- If counters ever move server-side, store only counts per day.

### Gaps
- The July 2026 Play Console reporting change was read from a search summary of the help page, not a direct fetch; confirm the metric names in the live Console.
- Whether Play Console UTM reports count traffic that lands from in-app browsers (TikTok webview opening play.google.com in a web page rather than the Play app) was not verified. The help text says "visited your app's store listing on the Play Store app", so web-rendered Play pages may be undercounted.
- Cloudflare Web Analytics' cookieless behavior was not verified in this research.
