# Packaging Panela do Quiabo (PixiJS 8 + Vite web game) as an Android app and publishing it on Google Play in Brazil (as of December 2026)

Research date: 2026-12-04/05. Sources are mostly official Google/Android, Capacitor and Brazilian government pages that were live in late 2026. Third-party and vendor claims are marked as such. Anything I could not confirm is listed under Gaps.

---

## 1. Wrapper options for an existing PixiJS/Vite web game (Capacitor, TWA/Bubblewrap/PWABuilder, Cordova, native WebView)

### Takeaway
For an offline-capable, no-backend PixiJS game whose free and multiplayer modes must be **app-only**, **Capacitor** (free, MIT; current stable is v9) is the strongest fit. It bundles the Vite `dist/` (about 44 MB of PNGs, well under Play's 200 MB base-module limit) inside the APK/AAB, works fully offline, provides native plugins (haptics, app lifecycle, splash) and is what comparable indie web games shipped with in 2025–2026. A TWA (Bubblewrap/PWABuilder) would have to load the public website, so the "app-exclusive" modes would be reachable on the web. It also depends on Chrome and a service worker for offline play, and it runs into the Families-policy wording about "mainly a webview of a website".

### Cited Findings
**Capacitor**
- Capacitor's docs call it a platform for cross-platform games with "broad support for WebGL and canvas rendering". They recommend using a game engine, and the only engine they cover is Phaser. The docs version selector shows **Capacitor v9** as current. — [Capacitor: Game Development](https://capacitorjs.com/docs/guides/games)
- Capacitor's target-SDK matrix: **9.x → targetSdk 37, 8.x → 36, 7.x → 35**. Each Capacitor Android major version supports only its matching target SDK, and a new major ships every year to track Google's August 31 deadline. In Capacitor 9 (AGP 9), if `targetSdkVersion` is not set in the app's `build.gradle`, it is inferred from `compileSdkVersion`. — [Capacitor: Setting Android Target SDK](https://capacitorjs.com/docs/android/setting-target-sdk)
- The Capacitor 8 baseline: `minSdkVersion = 24` (Android 7.0), compile/target SDK 36, JDK 21, AGP 8.13.0, Gradle 8.14.3. — [Capacitor 8 update guide](https://capacitorjs.com/docs/next/updating/8-0) (via search summary)
- The Capacitor 9 changes (AGP 9, higher Node/Gradle floors) come from a vendor blog and are not confirmed on an official page. — [Capgo: Preparing for Capacitor 9](https://capgo.app/ja/blog/preparing-for-capacitor-9/) (vendor, partly garbled)
- A PixiJS + HowlerJS game ("Sigma 18") shipped on iOS and Android with Capacitor and used plugins for native features. — [JavaScript in Plain English: Porting Sigma 18](https://javascript.plainenglish.io/porting-sigma-18-one-codebase-for-ios-and-android-327cccac918f) (member-only; seen via search snippet)
- **Comparable games shipped with Capacitor:**
  - *Fuel Field*: a Phaser roguelite wrapped with Capacitor, built in Android Studio and published on Google Play in 2026. The 12-tester/14-day rule "delayed his release by several months". — [Phaser.io interview, July 2026](https://phaser.io/news/2026/07/fuel-field-phaser-roguelite-interview)
  - *NICHLYST*: a vanilla JS/HTML5 game wrapped with Capacitor (post-mortem dated 2026-09-28). Closed testers on a Redmi Note 9 Pro found audio stutter that desktop never showed. The cause was GC from creating a new `Audio` element for every sound. The fix was a pool of 4 pre-allocated `HTMLAudioElement`s cycled round-robin. It ran with 13 testers, not the bare minimum of 12. — [HackerNoon post-mortem](https://hackernoon.com/building-a-33-ending-capacitor-game-without-a-framework-or-custom-backend)
- An anecdotal Phaser 3 + Capacitor APK report describes white screens, texture rendering failures and orientation problems. — [Phaser Discourse thread](https://phaser.discourse.group/t/phaser-3-capacitor-android-apk-white-screens-texture-rendering-failures-and-orientation-issues/15571)

**WebView performance (applies to Capacitor, Cordova and a plain native WebView alike)**
- In a long-running Capacitor discussion, users report that the Android WebView seems to get less CPU/GPU than the Chrome app. Animations that are smooth on iOS and desktop drop frames on Android. One team saw "significant slowdowns on many devices" with Capacitor while the same app as a PWA had none. These are anecdotes, not benchmarks. — [GitHub ionic-team/capacitor discussion #3899](https://github.com/ionic-team/capacitor/discussions/3899)
- WebView performance depends on the updatable System WebView provider, not the Android OS version. You can check it with `adb shell dumpsys webviewupdate`. — [Capgo capacitor-performance skill](https://unpkg.com/@capgo/capgo-skills@1.2.1/skills/capacitor-performance/SKILL.md) (vendor)
- PixiJS v8 is faster than v7 with both the WebGL and WebGPU renderers. The beta notes claimed up to 200% higher FPS than v7, measured in desktop Chrome Canary, not Android. — [PixiJS v8 launch blog](https://pixijs.com/blog/pixi-v8-launches); [v8.0.0-beta.0 release](https://github.com/pixijs/pixijs/releases/tag/v8.0.0-beta.0)
- PixiJS's WebGL renderer requires hardware acceleration. — [search summary of PixiJS docs/llms.txt](https://pixijs.com/llms.txt)

**Audio in the WebView**
- Backgrounded pages can have their AudioContext stopped. The common workaround is to suspend/resume on `visibilitychange`. `AudioContext.resume()` can also hang when the app is backgrounded (these are WebKit bugs, so the evidence is iOS-centric). — [WebKit bug 281566](https://bugs.webkit.org/show_bug.cgi?id=281566); [WebKit bug 263627](https://bugs.webkit.org/show_bug.cgi?id=263627)
- Capacitor users report inconsistent media behaviour in the Android WebView when the app is backgrounded, with no clean fix in the thread. — [Ionic Forum](https://forum.ionicframework.com/t/how-to-prevent-media-playback-video-audio-from-pausing-when-capacitor-app-is-backgrounded/250808)
- Background audio (not needed here) requires moving playback out of the WebView into a native plugin. — [Capawesome blog](https://capawesome.io/blog/how-to-play-audio-in-the-background-in-capacitor/)

**Trusted Web Activity (Bubblewrap / PWABuilder)**
- A TWA renders the developer's own PWA full-screen through a Custom-Tabs-based protocol. Ownership of the site is verified with Digital Asset Links. The host app has no access to the web content's state (cookies, localStorage). If Chrome is out of date, a Custom Tab with browser UI is substituted. TWA binaries are small. — [Chrome: Trusted Web Activity](https://developer.chrome.com/docs/android/trusted-web-activity); [Android: TWA overview](https://developer.android.com/develop/ui/views/layout/webapps/trusted-web-activities)
- Content in a TWA must meet PWA installability criteria. Failing to serve an offline resource (for example returning HTTP 200 for an offline request) causes user-visible problems, so an offline-capable service worker is required. — [web.dev: Using a PWA in your Android app](https://web.dev/articles/using-a-pwa-in-your-android-app)
- Lag on target API: in July 2026 the PWABuilder/Bubblewrap TWA template still had `targetSdkVersion 35` (compileSdk 36), and users had to open issues before the API 36 deadline. — [PWABuilder issue #6160](https://github.com/pwa-builder/pwabuilder/issues/6160)

**Cordova and other engines**
- Apache Cordova is still maintained: cordova-android 15.0.0 was announced on 2026-03-06. — [Cordova announcement](https://cordova.apache.org/announcements/2026/03/06/cordova-android-15.0.0.html)
- Construct 3's built-in Android export uses Cordova (on paid plans). Capacitor is only a community workaround, and Scirra said moving to it "would be a big job" and that it still uses the Android WebView. — [Construct: Building Android apps](https://www.construct.net/en/tutorials/building-android-apps-apks-in-construct-3-19); [Construct forum: Moving away from Cordova?](https://construct.net/en/forum/construct-3/general-discussion-7/moving-away-cordova-183821)

**Remote content and live updates**
- Play's Device and Network Abuse policy prohibits self-updating outside Play and downloading executable code. The restriction "does not apply to code that runs in a virtual machine or an interpreter… (such as JavaScript in a webview or browser)", but interpreted code loaded at runtime "must not allow potential violations of Google Play policies". The page showed a "Changes are coming to this policy!" banner. — [Play: Device and Network Abuse](https://support.google.com/googleplay/android-developer/answer/9888379?hl=en)
- Ionic Appflow (the original Capacitor live-update service) stopped selling new subscriptions in February 2025 and reaches end of life on **December 31, 2027**. Alternatives are Capawesome Cloud and Capgo (from about **US$12/month** billed annually, 14-day trial; vendor claim). — [Ionic Appflow migration article](https://ionic.zendesk.com/hc/en-us/articles/29907381079831); [Capgo: Appflow shutdown alternative](https://capgo.app/blog/appflow-shutdown-alternative/) (vendor)

**App size**
- The Play size limit is **200 MB compressed download** for the base module (and for each feature module). Asset packs can be up to 1.5 GB each, and the cumulative total is 4 GB. Above 200 MB, users on mobile data see a non-blocking warning dialog. — [Play Console Help: App size limits](https://support.google.com/googleplay/android-developer/answer/9859372?hl=en); [Android App Bundle guide](https://developer.android.com/guide/app-bundle)

### Inferences
- **Recommended stack:** Capacitor 8 (targetSdk 36, which meets Play's current requirement) or Capacitor 9 (targetSdk 37, ahead of the expected August 2027 deadline). Use the Vite build as `webDir`, ship all assets locally, and make no network calls. A second Vite entry/flag (for example `VITE_TARGET=app`) can include Livre/Galera/a dois only in the app build, while the Cloudflare build ships Daily only. This keeps the exclusive modes off the public site. A TWA cannot do this, because it would have to serve those modes from a public URL.
- The daily seeded panela can run offline in the app because it is date-seeded with no backend. Watch out for timezone and device clock manipulation: the daily seed should use the same timezone as the web (BRT), or the app and web dailies will disagree around midnight.
- "Native WebView" (a hand-written Kotlin activity hosting `android.webkit.WebView` with `WebViewAssetLoader`) uses the same Chromium WebView as Capacitor. It is lighter but gives up the plugin ecosystem and Capacitor's yearly target-SDK bumps. It is not worth it for one developer working with AI.
- For low-end Brazilian devices, test early on a real 2–3 GB RAM phone (the Redmi/Moto G class used in the post-mortem above). Cap the renderer resolution (for example `resolution: Math.min(devicePixelRatio, 2)` or lower on weak GPUs), atlas the PNGs, and consider converting art to WebP to cut the 44 MB. Keep the deterministic 60 Hz fixed step decoupled from render FPS so that a 30–45 FPS device still simulates identically.
- Audio: on the Capacitor `App` plugin's `appStateChange` (isActive=false) or `pause` event, call `audioContext.suspend()`, and resume on the next user gesture or foreground. Otherwise the procedural WebAudio music may keep playing or glitch. Avoid creating a new audio node graph or element per SFX (the NICHLYST GC-stutter lesson).
- Haptics: use `@capacitor/haptics` (light impact on merge, heavier on big fusions). Splash and icons: Android 12+ uses the system SplashScreen API. Capacitor's `@capacitor/splash-screen` and `@capacitor/assets` generate icon and splash sets. *(General knowledge, not re-verified in this session.)*
- Updates: ship gameplay changes as normal Play updates (free; reviews are usually fast once the account has history). Avoid paid live-update services. A live-update layer adds policy risk ("must not allow potential violations"), Data-safety implications for kids, and cost.

### Gaps
- I found no controlled benchmark of PixiJS v8 in Android System WebView on low-end devices, so on-device profiling is required (`adb shell dumpsys gfxinfo`).
- I found no 2025–2026 example of a game published via TWA, and no Families-specific statement about TWAs.
- Official Capacitor 9 minSdk/AGP requirements: only the target SDK (37) was confirmed.
- I found no source on Brazil's Android device or WebView version mix in 2026.

---

## 2. Google Play Console in 2026: account, testing gate, target API, developer verification, AAB/signing, review times

### Takeaway
Budget **US$25 one-time** and a personal account. Expect identity and payment verification of up to about 5 days, a device check through the Play Console mobile app, and a mandatory **closed test with ≥12 testers opted in for 14 consecutive days** before you can even apply for production. The production-access review usually takes ≤7 days, and the first production review can take "up to 7 days or longer". New apps must **target API 36 (Android 16)**. Brazil was the first country where **Android developer verification** became enforced (**30 Sep 2026**), but apps distributed through Play are registered via Play Console (over 99% automatically). A realistic first-launch timeline is about 4–6 weeks from account creation.

### Cited Findings
**Account and fees**
- There is a "US$25 one-time registration fee". Prepaid cards are not accepted, and the fee is not refunded if identity information is judged invalid. — [Play Console Help: Get started / registration](https://support.google.com/googleplay/android-developer/answer/6112435?hl=en)
- **Personal account** requirements: developer name, legal name, legal address, contact email and phone, developer email. Google shows the legal name, country and developer email publicly, and **"If you monetize, Google displays your full address."** — [Play Console Help: Required information to create an account](https://support.google.com/googleplay/android-developer/answer/13628312?hl=en)
- **Organization account** requirements: a **D-U-N-S number** ("You can't create an organization developer account without a valid D-U-N-S number"). D-U-N-S is free from Dun & Bradstreet but "can take up to 30 days". Google shows the D-U-N-S number, legal address and developer phone publicly. Email and phone are verified by OTP, and identity and payment verification can take up to 5 days. — [same page](https://support.google.com/googleplay/android-developer/answer/13628312?hl=en)
- New personal accounts must also verify access to a real, non-rooted Android phone (Android 10+) through the Play Console mobile app by scanning a QR code; it takes under a minute. — [Play Console Help: Device verification](https://support.google.com/googleplay/android-developer/answer/14316361?hl=en) (via search summary)

**The closed-test gate (personal accounts)**
- This applies to personal accounts "created after November 13, 2023". You must run a closed test with **at least 12 testers opted in continuously for at least 14 days**. Testers who opt out early don't count, and opting out and back in breaks the consecutive days. **Production and Pre-registration stay disabled** until the requirement is met. — [Play Console Help: App testing requirements for new personal developer accounts](https://support.google.com/googleplay/android-developer/answer/14151465?hl=en)
- After that, you click "Apply for production" on the Dashboard. The questionnaire covers (1) the closed test: how easy recruiting was, feature coverage, how usage compared with expectations, feedback and how it was collected; (2) the app: target audience, what makes the game unique, expected first-year installs; (3) readiness: changes made from testing. Review "usually takes seven days or less but can take longer". Google may ask you to keep testing if engagement is insufficient. Open testing unlocks only after production access is granted. — [same page](https://support.google.com/googleplay/android-developer/answer/14151465?hl=en)
- The minimum was lowered from **20 to 12 testers** (late 2024). — [Android Authority](https://www.androidauthority.com/google-play-app-testing-requirement-3510580)
- Third-party sources say organization accounts are exempt. The official page does not say so. — [dev.to: personal vs organization](https://dev.to/tizoc_araujo_3cd9fb67191f/google-play-personal-account-vs-organization-account-does-the-12-tester-rule-apply-to-you-242n) (third-party)
- Paid "12 testers" services are sold on Fiverr. Their compliance with the engagement questions is doubtful. — [Fiverr listing example](https://fiverr.com/zero_log/provide-12-closed-testers-and-guarantee-play-store-release)

**Target API level**
- **New apps and app updates must target Android 16 (API 36)** for phones and tablets. Existing apps must target ≥ API 35 by **31 Aug 2026** to stay visible to new users on newer Android versions. A Japanese-language version of the page mentions an extension request until 1 Nov 2026. — [Play Console Help: Target API level requirements](https://support.google.com/googleplay/android-developer/answer/11926878?hl=en); [developer.android.com target-sdk](https://developer.android.com/google/play/requirements/target-sdk)
- Third-party claim: on large screens (≥600dp), API-36 apps can no longer lock orientation or aspect ratio. No API 37 date had been published. — [dev.to migration checklist](https://dev.to/mr_manushukla/android-target-api-36-is-due-aug-31-2026-api-37-is-next-the-play-store-migration-checklist-2f9i) (third-party; check against Android 16 behaviour-change docs)

**Android developer verification (2026)**
- Timeline: June 2026, a system verification service starts rolling out. August 2026, limited-distribution accounts (students and hobbyists, up to 20 devices, no ID or fee) and an "advanced flow" for sideloading launch. **30 Sep 2026, enforcement starts for users in Brazil, Indonesia, Singapore and Thailand**. 2027, global rollout. — [Android Developers Blog, June 2026](https://android-developers.googleblog.com/2026/06/android-developer-verification.html)
- For Play developers, "over 99%" of Play apps were registered automatically. Developers should check the Play Console Home page and register any remaining apps by 30 Sep 2026, "or risk removal from Google Play". Unregistered apps can still be sideloaded via adb or the advanced flow. Participating stores include Google Play, Samsung Galaxy Store, Xiaomi GetApps, OPPO, vivo, HONOR and Transsion (Palm Store). — [same blog](https://android-developers.googleblog.com/2026/06/android-developer-verification.html); store list differs on [developer.android.com guides](https://developer.android.com/developer-verification/guides)

**AAB and signing**
- Size limits are calculated on the compressed download size of the uploaded **app bundle** (base module ≤200 MB). — [Play Console Help: App size](https://support.google.com/googleplay/android-developer/answer/9859372?hl=en)
- Since 2021 Google Play has required AAB for new apps (a third-party guide notes this). Play App Signing is part of the AAB flow. — [bugnet guide (third-party)](https://bugnet.io/blog/how-to-export-construct-3-game-as-android-app)

**Review times**
- Google has said reviews for certain developer accounts can take "up to seven days or longer in exceptional cases" (the notice dates from 2019). — [9to5Google, 2019](https://9to5google.com/2019/08/19/play-store-app-approval-longer-time/) (older than 2025; still the only official wording found)
- The review of the **Target audience and content** declaration "can take up to 7 days or longer". — [Play Console Help: Target audience and content](https://support.google.com/googleplay/android-developer/answer/9867159?hl=en)
- Third-party estimates for brand-new accounts range from 3 to 14 days and conflict with each other. — [Adalo 2026 timelines](https://studio.adalo.com/blog/how-long-does-app-store-review-take) (third-party)

### Inferences
- **Cost in BRL:** US$25 is charged to an international credit card, so the final BRL amount depends on the card's exchange rate plus IOF on foreign purchases. Expect roughly R$ 140–160 (unverified estimate). Every other step in this note can be done for R$ 0: Capacitor, Android Studio, Play Games Services, IARC rating, D-U-N-S, App Links and Install Referrer are free.
- **Personal vs organization:** with no ads and no IAP, a personal account does not expose the home address ("If you monetize…" is the trigger). That makes it the pragmatic choice. An organization account needs a CNPJ/MEI plus D-U-N-S (up to 30 days) and is only worth it if the owner already has a company. The tester-rule exemption for organizations is unconfirmed on official pages.
- **Tester recruitment:** the owner already runs TikTok and Telegram channels for the game, which is a natural pool of 15–20 testers (aim above 12 so dropouts don't reset the clock). Testers need a Google account and must opt in through the Play link. Because the audience includes minors, recruit adult or teen testers with family consent. Do not use paid tester farms: the production questionnaire asks about engagement and feedback, and fake testers risk rejection.
- **Realistic timeline:** day 0, account and payment (about 1–5 days for verification). Day 2–5, internal test and closed test start. Day 19+, apply for production (≤7 days). Then the production review plus the target-audience review (up to 7 days or longer, running in parallel). Launch is about 4–6 weeks after starting. Pre-registration is unavailable during this window for a new personal account.
- Portrait-locked games: check how Android 16 treats `screenOrientation="portrait"` on tablets and foldables, and design the letterbox or responsive layout so the pot still renders correctly in landscape on large screens.

### Gaps
- An official 2026 page restating the exact Play review SLA.
- Whether a new app created in Play Console after 30 Sep 2026 is registered for developer verification automatically. The likely answer is yes, but I did not confirm it.
- An official statement on whether organization accounts are exempt from the 12-tester rule.

---

## 3. Child-audience policies: Families, target audience, Teacher Approved, Data safety, IARC, privacy policy; Brazil's LGPD and ECA Digital (Lei 15.211/2025)

### Takeaway
Because the audience includes kids (and the cartoon art "appeals to children" regardless of what is declared), the app must comply with Google Play's **Families policy**. That means a privacy policy, accurate target-age declarations, no advertising ID or AD_ID permission, no location, only child-approved SDKs, and no personalised ads. A **Data safety form** is mandatory even when nothing is collected, plus an **IARC questionnaire** (ClassInd ratings in Brazil). In Brazil, the **ECA Digital** (in force since 17 Mar 2026, regulated by **Decreto 12.880/2026**) requires the most-protective defaults, parental-supervision tools and limits on interaction, and it bans loot boxes and profiling ads. A no-ads, no-IAP, no-account, no-online-chat, no-data game avoids most obligations. The law has no small-developer exemption, though, and items such as parental tools (Art. 17) and the child-safety impact assessment (Decree Art. 47) still need attention.

### Cited Findings
**Google Play: target audience and Families**
- In Play Console, App content → Target audience and content has these age groups: 5 and under, 6–8, 9–12 (children in most locales), 13–15, 16–17 (children in some locales), 18+. Select several groups only if the app is appropriate for each. Before starting, you must declare ads, provide app-access instructions and add a privacy policy. Including under-13 groups means **Families Policy Requirements apply** and a privacy policy is required. Google reviews the declaration ("up to 7 days or longer"). — [Play Console Help: Target audience and content](https://support.google.com/googleplay/android-developer/answer/9867159?hl=en)
- Families policy: "Imagery and terminology" that appeal to children can affect Google's assessment of your audience "even if you select an adult group". Changes to the target audience take effect only with an app update, and users must be notified if ads or IAP are added. — [Play Console Help: Families policies](https://support.google.com/googleplay/android-developer/answer/9893335?hl=en)
- Families functionality rule: **the app "must not mainly be a webview of a website"** or mainly drive affiliate traffic, unless the website owner permits it. — [same](https://support.google.com/googleplay/android-developer/answer/9893335?hl=en)
- Families data rules:
  - Apps solely targeting children must not transmit AAID, SIM/build serial, BSSID, MAC, SSID, IMEI or IMSI. They "should not request AD_ID permission when targeting Android API 33 or higher".
  - They must not request location permission or precise location, and must not request the phone number.
  - Mixed-audience apps must not transmit these identifiers for children or users of unknown age.
  - Apps solely targeting children may only include **APIs/SDKs approved for child-directed services**.
  - Social features need safety reminders and adult controls.
  - Apps must comply with COPPA, GDPR "and other applicable laws".
  — [same](https://support.google.com/googleplay/android-developer/answer/9893335?hl=en)
- Families ads rules (relevant if ads are ever added): only Families Self-Certified Ads SDKs, no interest-based ads or remarketing, no launch interstitials, rewarded ads must be closable after 5 s, and virtual coins must be distinguishable from real money. — [same](https://support.google.com/googleplay/android-developer/answer/9893335?hl=en)
- **Teacher Approved:** compliant apps "primarily for children" or mixed audiences that include children can be considered, but inclusion is not guaranteed. — [Families policies](https://support.google.com/googleplay/android-developer/answer/9893335?hl=en); [Target audience page](https://support.google.com/googleplay/android-developer/answer/9867159?hl=en); [Play Families program page](https://play.google.com/console/about/programs/families/)

**Data safety and privacy policy**
- **All** apps on closed, open or production tracks must complete the form: "Even developers with apps that do not collect any user data must complete this form". A privacy policy is required to complete it. Apps that are only on the internal testing track are exempt. — [Play Console Help: Data safety](https://support.google.com/googleplay/android-developer/answer/10787469?hl=en)
- "Collect" means transmitting data off the device, including data sent by SDKs and **data from a webview your app controls**. **Data processed only on the device is out of scope.** User-initiated disclosures and service providers are exceptions to "sharing". Developers must declare data collected by SDKs and say whether a deletion mechanism exists. Google enforces discrepancies, up to blocking updates or removing the app. — [same](https://support.google.com/googleplay/android-developer/answer/10787469?hl=en)

**IARC content rating**
- The content-rating questionnaire is mandatory and is completed under App content in Play Console. IARC issues ratings for multiple regions, and rating authorities can override them. — [Play Console Help: Content ratings](https://support.google.com/googleplay/android-developer/answer/188189); [Google Play: Classificações de conteúdo (pt)](https://support.google.com/googleplay/answer/6209544?hl=pt)
- Brazil is among the countries where mature content is blocked or filtered for users determined to be minors. ClassInd is Brazil's system within IARC. — [Google Play content ratings](https://support.google.com/googleplay/answer/6209544?hl=en) (via search summary)

**Brazil: LGPD (Lei 13.709/2018), Art. 14**
- Children's data must be processed in their "melhor interesse".
  - §1 requires "consentimento específico e em destaque" from at least one parent or guardian.
  - §4 forbids conditioning a child's participation in **games** or internet applications on providing more personal data than strictly necessary.
  - §5 requires reasonable efforts to verify parental consent.
  - §6 requires information in simple, clear language suited to both child and parent.
  — [Planalto: LGPD](https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2018/lei/l13709.htm)

**Brazil: ECA Digital (Lei 15.211/2025)**
- Scope (Art. 1): every IT product or service "direcionado a crianças e a adolescentes" **or likely to be accessed by them**. "Acesso provável" covers sufficient probability of use and attractiveness, considerable ease of access, or significant privacy risk. — [Planalto: Lei 15.211/2025](https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2025/lei/L15211.htm)
- Key articles:
  - Art. 7: defaults must be "o modelo mais protetivo disponível".
  - Art. 12: **app stores and operating systems** must take proportional, auditable age-assurance measures, provide an **age signal to developers via API** (§1, data minimisation), and require "consentimento livre e informado" of parents for minors' downloads (§2; presumed consent prohibited).
  - Art. 17: providers must offer accessible parental-supervision settings and tools, including features to **limit and monitor time of use** (IV), with highest protection by default (§4).
  - Art. 18: parents must be able to restrict purchases and see the adult profiles their child interacts with.
  - **Art. 20: "São vedadas as caixas de recompensa"** in games aimed at or likely accessed by minors.
  - Art. 21: games with messaging, audio, video or content exchange must follow Lei 14.852/2024 safeguards and **limit interaction features by default**, ensuring parental consent.
  - Arts. 22 and 26: no profiling-based ads and no behavioural profiling of minors for advertising.
  — [same](https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2025/lei/L15211.htm)
- Sanctions (Art. 35): warning with up to 30 days to fix; a fine of up to **10% of Brazilian group revenue**, or, where revenue is unavailable, **R$ 10 to R$ 1,000 per registered user, capped at R$ 50 million per infraction**. Suspension or prohibition only through the courts. In force on **17 March 2026** (Art. 41-A, as amended by Lei 15.352/2026). — [same](https://www.planalto.gov.br/ccivil_03/_ato2023-2026/2025/lei/L15211.htm); [Olhar Digital, 17 Mar 2026](https://olhardigital.com.br/2026/03/17/internet-e-redes-sociais/eca-digital-entra-em-vigor-nesta-terca-saiba-o-que-muda-na-internet-brasileira/)
- **Decreto 12.880, 18 Mar 2026 (regulation):**
  - ANPD regulates and supervises (Art. 1).
  - Art. 9 addresses mechanisms of excessive use (examples include hidden stopping points, unsolicited content, rewards for time spent).
  - Art. 10 says ANPD will set minimum "segurança por padrão" rules and bans manipulative practices, including hindering parental supervision.
  - Art. 12 §2 lists rating risks: interaction features, loot boxes (banned), compulsive engagement, microtransactions, manipulative practices.
  - Art. 12 §§3–4 require a clear, standardised age rating, and **terms of use stating the rating in Portuguese**.
  - Art. 14 III requires effective parental-supervision tools with blocking configurable by guardians, for content inappropriate for some ages.
  - **Art. 23 §1**: a game version without loot boxes, or with them "restringir totalmente por padrão", needs **no age verification**.
  - **Art. 25**: stores and operating systems must give apps free age signals limited to minimum-age confirmation (no birth dates). They must ask for age at account creation, use a reliable age-assurance method, and require guardian authorisation for children's downloads. If the app's own check conflicts with the signal, the app applies the more protective measure (§4).
  - Art. 24: age-assurance proportionality to risk and data minimisation.
  - Art. 40 §2: no penalties for isolated or residual failures.
  - Art. 45: transparency reports only for apps with >1 million registered child users.
  - **Art. 47: child-safety impact assessments for child-directed or likely-accessed providers, with no size threshold stated.**
  - Art. 49: ANPD adopts a "responsive", risk-based approach.
  - **No general exemption** for low-risk services, account-less services or services that collect no data.
  — [Planalto: Decreto 12.880/2026](https://www.planalto.gov.br/ccivil_03/_Ato2023-2026/2026/decreto/D12880.htm)
- Enforcement focus so far: MJSP asked ANPD to prioritise monitoring of paid loot-box games that had not implemented age verification. A technical note lists 15 titles. — [MJSP Nota Técnica 55 (gov.br)](https://www.gov.br/mj/pt-br/assuntos/noticias-1/mjsp-pede-a-anpd-que-monitore-jogos-eletronicos-com-caixas-de-recompensa-que-nao-implementaram-verificacao-de-idade/NotaTcnican55.pdf) (via search summary)
- Press reading for games: loot boxes are banned, self-declaration is no longer enough where age verification applies, minors' accounts must be linked to a guardian, player chat is restricted, and commercial behavioural analysis is banned. — [Forbes Brasil, Apr 2026](https://forbes.com.br/forbes-mkt/2026/04/eca-digital-como-as-novas-regras-afetam-negocios-no-mundos-dos-games-e-da-tecnologia/) (press, no article numbers)

**Google's implementation: Play Age Signals API**
- The API "started returning age signals for users in Brazil" on **17 March 2026** to meet ECA Digital requirements. Default ranges are 0–12, 13–15, 16–17 and 18+. — [developer.android.com: Use Age Signals API](https://developer.android.com/google/play/age-signals/use-age-signals-api)
- Library history:
  - 0.0.4 (Jul 2026) requires `requestAgeSignalsAccess()` (in-app Play prompt) plus `checkAgeSignals()`.
  - 0.0.6 (**Nov 2026**) adds `getApplicableAgeFeatures()` to check whether `MANDATORY_SHARING` applies to the user.
  - The API also handles "significant changes" that require parental approval and revoked approvals.
  — [Age Signals release notes](https://developer.android.com/google/play/age-signals/release-notes); [Age Signals overview](https://developer.android.com/google/play/age-signals/overview)
- Terms: the signal may be used **only** to provide age-appropriate experiences, never for ads, marketing, profiling or analytics. Only apps updated by Google Play may use it. The library itself collects no data (Data safety: "No data is collected"). — [Age Signals overview](https://developer.android.com/google/play/age-signals/overview)
- Third-party claim (Didit, 22 Nov 2026) that sharing becomes "mandatory" from January 2027. — [Didit blog](https://didit.me/pt-BR/blog/brazil-eca-digital-google-play-age-signals/) (vendor; unconfirmed). Separately, Google extended the API globally from July 2026. — [Mobile Time](https://www.mobiletime.com.br/terra-externa/29/07/2026/google-amplia-globalment/)

### Inferences
- **Declare the audience honestly** (likely 6–8, 9–12, 13–15, 16–17 and 18+, or start at 9–12). The art style will pull the app into Families review whatever is declared. Families compliance is easy for this app: no ads SDK, no analytics SDK, no AD_ID permission (make sure no Capacitor plugin or Firebase pulls in `com.google.android.gms.permission.AD_ID`; strip it with `tools:node="remove"`), no location, no accounts.
- **Data safety: "No data collected/shared" is achievable** only if the app build makes zero network calls. That means removing any Cloudflare Web Analytics beacon, remote fonts, or fetches of daily content from the web build, because data from a webview the app controls counts. Install Referrer and share-sheet sharing stay on-device or user-initiated. If Play Games Services is added, its Google-profile data must be declared.
- **Privacy policy:** host it for free as a pt-BR page on the existing Cloudflare Pages site (for example `/privacidade`). Write it in simple language for both kids and parents (LGPD Art. 14 §6), state that no personal data is collected, give a contact email, and state the age rating (Decree Art. 12 §4 asks for the rating in the Portuguese terms of use). Link it inside the app as well.
- **ECA Digital exposure for this design:**
  - No loot boxes, IAP, ads, profiling or online chat means Arts. 18, 20, 21, 22 and 26 are not triggered. "Panela da Galera" and "a dois" are same-device pass-and-play, not online interaction under Art. 21. This reading is not settled; if online play is ever added, Art. 21 defaults and Families social-feature rules apply.
  - Age verification is not required, because there is no age-gated content or feature (Decree Art. 23 §1 logic).
  - Art. 17 (parental supervision including time limits) is the open question for an offline game. A cheap good-faith measure is an optional "Área dos responsáveis" with a session-time reminder and limit, protected by a simple adult gate (for example a math question).
  - Also keep a short written child-safety impact assessment (Decree Art. 47) in the repo.
  - The daily one-attempt design already avoids the "rewards for time spent" pattern in Decree Art. 9. Avoid adding streak rewards or "come back" pushes aimed at kids.
- **Play Age Signals:** probably not needed at launch, because there is no feature to gate. Calling the API would add a Play prompt for users. Re-evaluate if the "mandatory sharing" regime from 2027 creates duties for apps, or if features such as online multiplayer are added later. With supervised child accounts, a "significant change" may require parental approval.
- Fines are calculated per registered user when revenue is unavailable. An app with no registration has a tiny exposure base, but that is not a reason to ignore the law.

### Gaps
- No ANPD guidance was found on how Art. 17 parental tools apply to offline, account-less games, or on "acesso provável" thresholds. ANPD's GTT-6 report ([gov.br PDF](https://www.gov.br/anpd/pt-br/cnpd-2/grupos-de-trabalho/relatorio-gtt-6-cnpd_-2026.pdf/@@display-file/file)) was only seen as a table of contents.
- Whether Play Games Services is an "approved for child-directed services" SDK under Families. It is governed by the Google API Services User Data Policy ([Play Families program page](https://play.google.com/console/about/programs/families/)), but I found no explicit approval.
- The exact Teacher Approved benefits in 2026 (Kids tab or badge) were not confirmed.
- The cost of the IARC questionnaire (believed to be free) was not confirmed by a source.
- The Mattos Filho practical guides to ECA Digital were blocked (HTTP 403).

---

## 4. Store listing and ASO for Brazil

### Takeaway
Hard limits are a **30-character title** and an **80-character short description**. You need a 512×512 icon, a 1024×500 feature graphic, 2–8 phone screenshots, and an optional YouTube preview video (games need one for some Play surfaces). Banned wording includes "melhor", "#1", "grátis por tempo limitado", calls to action like "baixe agora", and emojis in the title or short description. Pre-registration is locked until the 12-tester gate is passed. Custom store listings per country exist but matter little for a pt-BR-first game.

### Cited Findings
- Title: "Your app title must be 30 characters or less". No emojis, emoticons or repeated special characters in the title, icon or developer name. No ALL CAPS unless part of the brand. No performance or ranking claims ("#1", "App of the year", "Popular"), price or promo text ("free for limited time"), or Play-program terms ("Editor's choice", "New"). No keyword stuffing, no unattributed testimonials, no claims like "best game ever". — [Play Console Help: Metadata policy](https://support.google.com/googleplay/android-developer/answer/9898842?hl=en)
- Graphic assets:
  - Icon: 512×512 32-bit PNG with alpha, ≤1,024 KB.
  - Feature graphic: 1024×500 JPEG/24-bit PNG, no alpha. Avoid pure white, black or dark-gray backgrounds; alt text ≤140 characters.
  - Phone screenshots: 2–8, 320–3,840 px per side, ≤8 MB, 9:16 or 16:9.
  - For large-format promotion of **games**: at least three 1080×1920 portrait (or 1920×1080 landscape) in-game screenshots.
  - Short description: ≤80 characters, no emojis, ★ symbols, line breaks or emphasis caps. No "download now / play now" CTAs in the short description, screenshot taglines or video copy.
  - Screenshot taglines must cover <20% of the image.
  — [Play Console Help: Preview assets](https://support.google.com/googleplay/android-developer/answer/9866151?hl=en)
- Preview video: a single public or unlisted YouTube URL with monetization off. It must not be age-restricted and must be embeddable. Only the first 30 s autoplay (muted). Show real gameplay in the first 10 s, and at least 80% of the video must represent the experience. "Games require a preview video to appear in certain parts of Google Play". — [same](https://support.google.com/googleplay/android-developer/answer/9866151?hl=en)
- Pre-registration: available per country, with a 90-day window from opening (if the game hasn't launched within 90 days, the campaign ends everywhere). Up to 2 apps in pre-registration at once. Optional pre-registration rewards (one-time product). **New personal accounts must meet the testing requirements before they can use pre-registration.** Pre-registered users can be invited to closed tests. — [Play Console Help: Pre-registration](https://support.google.com/googleplay/android-developer/answer/9859047?hl=en); [Play Console: Pre-registration](https://play.google.com/console/about/pre-registration/)
- Custom store listings can tailor the listing by country or for a pre-registration campaign. Open testing gives a public test version on Play. — [Play Console: Release with confidence](https://play.google.com/intl/en-GB_ALL/console/about/guides/releasewithconfidence)

### Inferences
- Title ideas within 30 characters, no emoji: "Panela do Quiabo: Jogo de Fusão" is 31, too long. "Panela do Quiabo – Funde Tudo" is 29. "Panela do Quiabo" (16) plus a short keyword after it also works. The default listing should be **pt-BR** (set the default language to Português (Brasil)), with an optional en-US translation later.
- Candidate pt-BR keywords for the full description (Play indexes the title, short and full description): "jogo de fusão", "juntar frutas/peças", "jogo de cair e juntar", "jogo para jogar junto no mesmo celular", "jogo offline", "sem anúncios", "jogo brasileiro", "festa/família". Note that "sem anúncios" is a factual feature claim and is allowed, but "grátis por tempo limitado" is not.
- Screenshots should show actual in-pot gameplay in portrait 1080×1920, with short pt-BR taglines (<20% of the area), including one for each app-exclusive mode (Livre, Galera, a dois). The preview video can reuse TikTok gameplay footage, but must not include TikTok watermarks, "baixe agora" or episode numbers. It must be uploaded to YouTube with monetization off. This also respects the existing studio rule of never showing answers.
- The closed-test period doubles as an "early access" window. Promote the Play closed-test opt-in link on TikTok and Telegram. Pre-registration only becomes available after production access, so it is not useful for the first launch.

### Gaps
- An official full-description character limit (commonly 4,000) was not confirmed in this session.
- No pt-BR keyword volume data was found. Free tools such as Play Console's own acquisition reports are only available after launch.
- No 2026 data on the ASO impact of the "Sem anúncios" claim or the Teacher Approved badge.

---

## 5. Android App Links / deep links and the Play Install Referrer for challenge links

### Takeaway
Host `/.well-known/assetlinks.json` on `quiabo-mocassim.pages.dev`, and add an `autoVerify` intent filter in the app. On Android 12+, verified links (`https://quiabo-mocassim.pages.dev/...`) then open the installed app directly. For users without the app, the web page can link to Play with `&referrer=<encoded challenge>`, and on first launch the app reads that string through the Install Referrer library (available for 90 days). One gotcha: classic intent filters match host and path, not query strings, so today's `/?d=3&p=12345` format would capture the whole homepage. A dedicated path such as `/desafio/...` is cleaner.

### Cited Findings
- With `android:autoVerify="true"` on an intent filter with VIEW, BROWSABLE + DEFAULT and http/https, Android (6.0+) fetches `https://<host>/.well-known/assetlinks.json` for each host. On Android 11 and lower, all hosts must verify. On Android 12+, test with `adb shell pm verify-app-links --re-verify PKG` and `adb shell pm get-app-links PKG` (state `verified`). Only one app can be associated with a domain on a device. Users can manually approve domains through `ACTION_APP_OPEN_BY_DEFAULT_SETTINGS`. — [Android: Verify App Links](https://developer.android.com/training/app-links/verify-applinks)
- assetlinks.json update latency: on Android 15+, periodic re-verification can take up to 7 days to propagate. On Android 14 and lower, changes are only picked up on install or update. Server-side caches can delay delivery for hours. — [same](https://developer.android.com/training/app-links/verify-applinks)
- Install Referrer: returns the referrer URL plus click and install timestamps "straight from the Play Store". It is available for **90 days** and doesn't change unless the app is reinstalled. Call it once on first launch. It requires Play Store app ≥8.3.73. There is a Kotlin/Java client library, and an AIDL API for other languages. — [Play Install Referrer Library](https://developer.android.com/google/play/installreferrer/library?hl=en); [Install Referrer API](https://developer.android.com/google/play/installreferrer/igetinstallreferrerservice)
- A custom parameter is passed by appending `&referrer=...` to the Play Store link, and the app parses it on first open. This doesn't work when you don't control the Play link, or with Chrome intents. — [Branch: Technical guide to Google Play referrer](https://www.branch.io/resources/blog/technical-guide-to-google-play-referrer/) (third-party)

### Inferences
- **Recommended flow:**
  1. Share links keep pointing to the web (the web stays the daily-mode home, and kids without the app can still play).
  2. The app declares an App Link for the challenge path.
  3. If the app is installed, Android opens it and the Capacitor `App.addListener('appUrlOpen')` handler parses `d`/`p` and opens the challenge.
  4. If it is not installed, the web page shows a "Jogue no app (modos extras)" button linking to `https://play.google.com/store/apps/details?id=<pkg>&referrer=` followed by `encodeURIComponent('d=3&p=12345')`.
  5. On first launch, the app reads the referrer once (a small Capacitor plugin or community plugin wrapping `com.android.installreferrer`) and jumps to the challenge.
  None of this transmits data off the device, so Data safety is unaffected.
- **assetlinks.json must contain the SHA-256 of the Play App Signing key** (from Play Console → App integrity), not just the upload or debug key. Otherwise links verify on dev builds and fail in production. *(Standard practice; not explicitly confirmed in the fetched page.)*
- Cloudflare Pages: put `public/.well-known/assetlinks.json` in the Vite project, then confirm after deploy that it is served at exactly that URL with HTTP 200, no redirect and `application/json`. Test, because dot-directories and Pages redirect rules can interfere. Changing the file later propagates slowly (up to 7 days on Android 15+).
- **Query-string gotcha:** pre-Android-15 intent filters cannot match `?d=` query parameters, so a filter on path `/` captures the homepage too. App users tapping any homepage link would land in the app, which may be acceptable but is surprising. Moving future challenge links to `/d/3/12345` or `/desafio?d=3&p=12345` with a `pathPrefix` filter avoids this. Android 15+ "dynamic app links" reportedly add query matching through assetlinks.json. *(Not verified in this session.)*
- A `*.pages.dev` subdomain works for App Links because each Pages project controls its own `/.well-known/`. A custom domain later would need a new assetlinks.json and an app update with the new host.

### Gaps
- An official confirmation of the Play Store `referrer` parameter format from Google (only the third-party Branch guide was read).
- Documentation of Android 15+ dynamic App Links query matching.
- Whether Cloudflare Pages serves `.well-known` from a Vite `public/` folder without extra configuration (needs a deploy test).

---

## 6. Google Play Games Services v2 (sign-in, achievements, leaderboards, saved games): requirements and whether it is worth it

### Takeaway
PGS v2 is free and signs in automatically in the background (no button), but it is not worth it at launch. It cannot be the game's primary identity, it adds Google-profile data to the Data safety and Families analysis (its child-directed approval is unclear), it needs a native plugin bridge from the WebView, and the game's social hook (the daily share card) lives on the web anyway. Revisit later if Panela Livre needs global leaderboards.

### Cited Findings
- In PGS v2, authentication "occurs automatically in the background when the game launches" with no manual sign-in button. Players without a PGS profile may be prompted to create one, and these prompts can be suppressed in the manifest under some conditions. Sign-in is required for achievements and leaderboards. — [Android: PGS platform authentication](https://developer.android.com/games/pgs/platform-authentication); [PGS Android sign-in](https://developer.android.com/games/pgs/android/android-signin)
- "You must not use Play Games Services as your game's primary identity system to manage your player's in-game account, game progress, or inventory". Games should use their own login (for example Sign in with Google). PGS v2 cannot request additional OAuth scopes, and automatic sign-in increases login quota usage. — [same](https://developer.android.com/games/pgs/platform-authentication)
- Google's child-directed guidance lists the Google API Services User Data Policy, which covers "Google Sign in and Play Games Services", among the policies to review. Apps solely targeting children may only include APIs or SDKs approved for child-directed services. — [Play Families program page](https://play.google.com/console/about/programs/families/) (via search summary); [Families policies](https://support.google.com/googleplay/android-developer/answer/9893335?hl=en)
- Data collected by SDKs must be declared in Data safety. — [Data safety help](https://support.google.com/googleplay/android-developer/answer/10787469?hl=en)

### Inferences
- **Skip PGS for v1.** Local `localStorage`/Capacitor Preferences covers progress. Pass-and-play modes don't benefit from Google identity. Leaderboards in an endless mode invite cheating-pressure and comparison stress for kids, and achievements are a modest retention lever that the owner's "fun from day 1" design doesn't need.
- If added later: a WebView game needs a Capacitor plugin that wraps the native PGS v2 SDK (community plugins exist but were not evaluated). The Data safety form would have to change from "no data collected" and Families review would recheck it. Make it optional: the game must work fully without a PGS profile.
- Saved Games (cloud saves) adds no value because there are no accounts and no progression economy.

### Gaps
- Whether PGS v2 is explicitly approved for apps "solely targeting children", and the exact Data safety disclosures PGS requires, were not found.
- No maintained 2026 Capacitor PGS v2 plugin was evaluated.
- No data on PGS's retention impact for small casual games.
