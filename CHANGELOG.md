# Changelog

Release history starts at v3.0.0.

## v4.0.8 (2027-01-02)
- Moved Square Up: Game of Fate from Trigger Tasks to a manual one-time event task directly below Daily Task. Click Run, then open the challenge page or enter a match to let the task take over and stop after the results.
- Handled the curio tutorial overlay prompts during Square Up matches.
- Known limitation: Auto Loadout may still fail to read which preset is in use during setup; if that happens, enter the match manually so the task can take over.

## v4.0.7 (2027-01-02)
- Added a trigger task for the 4.0 dice event (Square Up: Game of Fate) on Simplified Chinese and English game clients. It handles tutorial prompts, equips a loadout, selects the difficulty (including Hard then Duel with a confirmation guard after a lost or interrupted Duel) and plays matches across all emblems (#1977).
- Fixed Boss HP bar detection in PC game windows narrower than 16:9 by anchoring the search region to the top edge of the window (#2014).
- Fixed 4-Cost Echo boss selection by verifying portrait list scrolling and scaling Guidebook coordinates across resolutions (#2020).
- Nightmare Nest now resumes partially completed named nests and rechecks missing progress once before moving on (#2019).
- In the cloud game, reward dialogs now recheck a fresh frame before retrying ESC (#2009).
- Added 3840x2160 to the game window resize options.
- Updated ok-script to 3.0.40. This verifies Windows child-session agent elevation and readiness before starting or resuming tasks, and skips automatic startup update checks in local source checkouts while explaining unsupported update environments.

## v4.0.6 (2027-01-01)
- Added experimental Mac installers for Apple silicon (macOS 15 or newer). Drag the app from the DMG to Applications, eject the image and open it. The window runs the existing foreground commands: enter the game, read the daily status and the guarded Daily Task. Opening the app does not start the game.
- The Mac version updates itself from GitHub, or from MirrorChyan with the China package. China and Global are download and update routes: both support only the global client in Simplified Chinese on the Asia server, full screen on a 1920×1080 main display, already signed in and kept in front.
- The Mac app is not signed or notarized by Apple, so macOS may block the first launch.

## v4.0.5 (2027-01-01)
- Fixed Garden stopping with a recognition error when tiny decorative text was read below the weekly points on the guide page (#2008).
- Auto Combat no longer crashes when the current character is briefly not recognized (#2016).
- Added experimental foreground support for the global client on Apple Silicon Macs, run from source: entering the game, reading daily status and a guarded Daily Task. It needs Simplified Chinese, the Asia server, a 1920×1080 full-screen main display and an existing login. There is no Mac installer, and the game must stay in front. See docs/development/mac-foreground.md.
- Removed thin gaps in the borders of buttons, option cards and task rows.

## v4.0.4 (2026-12-31)
- Fixed the cloud game browser closing right after launch in v4.0.3 (#2005).
- When the reward chest in a domain cannot be reached after two tries, the run now leaves the domain and retries within the existing limit instead of ending the task with an error (#2001).
- When Cultivation Target cannot run, the notification now says whether Simplified Chinese was not detected from the game window title or the task was not loaded. Daily Task still farms Tacet Suppression instead.

## v4.0.3 (2026-12-30)
- Auto Main Quest alerts you and hands over control when it gets stuck. Once you clear the obstacle, it resumes automatically and notifies you once.
- On the Simplified Chinese game client, you can pick 4-Cost bosses by portrait. Your selection survives restarts. The Simplified Chinese app also lets you choose multiple nests or one Tacet Field by icon and name.
- Cloud players can choose how the game locks the mouse. When farming 4-Cost Echoes with teleport enabled, you can allow browser restarts after errors. This is off by default.
- Manual Standard Fusion on the Simplified Chinese client can repeat batches and stay on the fusion screen. Lock every Echo you want to keep first. Unlocked Echoes may be consumed even without a discard mark.
- Fixed timeouts after selecting an Echo’s main stat. Batch enhancement now preserves other screenshots.
- Fixed F2 targeting for weekly bosses and Tacet Fields, weekly progress readings and detection of the fifth cultivation reward when the last card is clipped.
- Fixed a retry failure when connecting to an already connected child session.

## v4.0.2 (2026-12-27)
- Daily Task claims pending seven-day sign-in gifts one at a time instead of skipping the page when two or more are available (#1974).
- Daily Task closes the Battle Pass reward result popup, so it no longer reports claimed rewards as skipped (#1972).
- Domain runs detect the reward chest icon more reliably at 2560×1440 (#1938). If the chest still cannot be reached, the run leaves the domain and tries again with a retry limit instead of ending the Daily Task (#1668).
- Resonator material farming no longer stops when the same material name is read in Simplified and Traditional characters (#1937). It confirms the notice for areas opened ahead of the story (#1976) and finds Echo rows with two-line names or far down a long list (#1975).
- Auto Login keeps checking for the monthly card for one minute after login, so a late card is claimed (#1936).
- Auto Combat reads a full Concerto ring correctly at resolutions below 1080p, so supports leave with their Outro Skill as intended (#1971).
- Fixed the squeezed layout of the multi-account configuration dialog (#1979).
- The Echo box step recognizes the "Valuables" Bag tab in the English client. Later steps have not been checked in English yet (#1922).
- Updated ok-script to 3.0.35. This fixes a startup crash with older Visual C++ runtimes (#1948), cropped screenshots in Windows child sessions with display scaling, child sessions that never connected because the helper started under the system account, and pages that could push the main window past the screen edge.

## v4.0.1 (2026-12-23)
- When paired with just a healer, Aemeath now stays on the field and attacks whether or not she triggers her Intro Skill.
- Fixed a crash that could occur when restarting Windows Graphics Capture (WGC).

## v4.0.0 (2026-12-23)
- Daily Task now dismisses the free Battle Pass reward popup with Confirm and checks that the Battle Pass page has returned before continuing. The paid track stays locked.

## v3.8.39 (2026-12-22)
- Auto Combat now recognizes Anna and uses her Fusion support rotation.
- Login waits through long game updates and reconnects to the restarted client without opening a second copy.
- Daily Task now checks for check-in gifts and collects mail attachments at the start of each run. You can turn off Claim Version Rewards, which is enabled by default.
- Removed the expired version 3.8 GalGame and Rahai Blocks tasks.

## v3.8.38 (2026-12-22)
- When farming Nameless Explorer Echoes in the F2 challenge, the task now verifies Rechallenge and waits for the boss before moving. It stops if the arena stays empty.
- In the cloud browser, the pointer is hidden over the game and centering the camera no longer moves it. You can turn either option off in Cloud Game settings.
- Added a local configuration transfer module with backups. Transferring browser login data requires separate permission on export and import. There is no in-app button yet.

## v3.8.37 (2026-12-21)
- The cloud browser now adjusts its window once to fit the game around the toolbar and borders, then respects manual resizing.
- Daily tasks in the browser now check the Battle Pass title and level so the XP bar no longer causes rewards to be skipped.
- When farming Resonator materials in Simplified Chinese, OK-WW rechecks stock on the cultivation page if reward details are unreadable. It stops if the increase cannot be verified.

## v3.8.36 (2026-12-20)
- When changing Echo main stats in the Simplified Chinese game, OK-WW now distinguishes CRIT Rate from CRIT DMG and stops if it cannot verify the selection.
- In browser mode, daily tasks open the Battle Pass from the Terminal and skip rewards if the page cannot be verified.

## v3.8.35 (2026-12-19)
- Cloud startup checks the browser page size even when the desktop window is smaller. On PC, OK-WW checks for an existing game process or window before launching again.
- Cultivation farming follows the selected material row, checks weekly attempts and stops if the map opens instead of the challenge.
- Echo enhancement now supports a second optional substat group. Either group can qualify on its own. Existing settings stay in effect.
- Daily tasks now report skipped Battle Pass rewards when the page cannot be detected.
- 4C Echo farming waits through brief reconnects and checks the dungeon and Rechallenge prompt before retrying.

## v3.8.34 (2026-12-18)
- After revival, OK-WW waits for the open world before looking for a healing waypoint. If the map does not appear, it retries from the Guidebook once.
- Nightmare Nest now limits repeated fights after pickup, return teleports and visits with zero progress. Stalled nests are skipped for the rest of the run.
- If the selected PC window disappears and no device is connected, OK-WW keeps PC selected. To hide the browser, turn off “Enable Cloud Game” in Cloud Game settings and restart OK-WW.
- When the game uses Traditional Chinese, automatic login now recognizes the “點擊連線” prompt even when OCR converts it to “点击联线”.

## v3.8.33 (2026-12-18)
- After revival, OK-WW waits for the open world before looking for a healing waypoint. If the map does not appear, it retries from the Guidebook once.
- Nightmare Nest now limits repeated fights after pickup, return teleports and visits with zero progress. Stalled nests are skipped for the rest of the run.
- If the selected PC window disappears and no device is connected, OK-WW keeps PC selected. To hide the browser, turn off “Enable Cloud Game” in Cloud Game settings and restart OK-WW.
- When the game uses Traditional Chinese, automatic login now recognizes the “點擊連線” prompt even when OCR converts it to “点击联线”.

## v3.8.32 (2026-12-18)
- When the game uses Traditional Chinese, automatic login now recognizes the “點擊連線” prompt even when OCR converts it to “点击联线”.

## v3.8.31 (2026-12-16)
- Added offline installers ending in `-http-update.exe`. They update from ZIP packages without Git or pip. The original installers remain available.
- Portable packages now include `ok-ww.exe` alongside `ok-ww.cmd`. Users upgrading a CMD-only copy can run the CMD once to add the EXE.
- Cloud browser play now supports 1080p, 900p and 720p. Optional compatibility mode limits repeated Esc presses while recovering from menus.
- Account switching now checks for the Connect prompt before clicking and dismisses monthly card and reward popups that can block logout.

## v3.8.30 (2026-12-13)
- Updated ok-script to 3.0.27b2. In a Windows child session the game is no longer pulled to the front every half second; it comes forward only when a task clicks or presses a key, so you can use OK-WW's own window while it waits for triggers or watches the screen.

## v3.8.29 (2026-12-13)
- Weekly boss and Forgery Challenge selection: after the first scroll of the Guidebook list, the target row is now confirmed before clicking, so a row further down (such as row five) is no longer picked by mistake (#1894, #1895).
- Livestream Code Redemption: waits 3 seconds between codes, so the second and third codes are not sent back to back (#1929).
- Multi Account Daily Task: in a Windows child session it no longer looks for the sign-in window on your own desktop and lets the normal login step sign in, so it no longer stops after switching accounts. If clicking an account in the list fails, it selects the account with the arrow keys instead (#1921).

## v3.8.28 (2026-12-12)
- New task "4.0 Livestream Code Redemption" (listed second until the codes expire on 2026-12-14 00:00 UTC+8): redeems NEWFEDERATION, CHAPTEROFTHEYEAR and MECHREADY in Terminal > Settings > Other Settings > Account, then claims the mail rewards. Daily Task and the per-account Multi Account Daily Task run it once for each account (by UID) and remember it; running the task directly always redeems.
- Updated ok-script to 3.0.27b1. Cloud game capture now drives Chrome or Edge over the DevTools Protocol, so Playwright and its Node.js runtime are no longer installed, and Chrome is preferred over Edge (#1905).
- Smaller package: OpenCV and OpenVINO now use minimal builds with only the modules ok-ww needs.
- Rahai Blocks: clicks the reward popup again (up to 4 times) while it is still shown, instead of failing after one click (#1893).

## v3.8.26 (2026-12-11)
- Updated ok-script to 3.0.26. Closing ok-ww now signs out the Windows child session only if ok-ww started it, so it no longer ends a child session shared with OK-Manager and the game running in it. Tab labels that do not fit, such as the English task filter tabs, are now shortened with an ellipsis and show the full name on hover instead of being cut off.
- README and docs: recommend OK-Manager for downloading and managing ok-ww, and show an animated tour of the current UI.

## v3.8.25 (2026-12-10)
- Updated ok-script to 3.0.24. GPU driver post-processing checks now skip RDP sessions and run asynchronously, and a WGC capture fallback race when switching window classes is fixed.
- Daily Task: leaves a realm cleanly after relogging before opening the daily page, avoiding failures when a relog starts inside a realm.
- Skill cooldown OCR: falls back to a dim-text threshold when cooldown digits are unreadable, and fixes crossed-slot re-OCR during dim fallback.

## v3.8.24 (2026-12-09)
- 3.8 GalGame: retry entering the journey up to 3 times until leaving the activity lobby, avoiding repeated reward-page clicks and false return-to-lobby errors when a click does not register.
- 4C Echo farming: skip open-world boss teleportation for Fenrico when farming inside a domain so continuous domain restarts proceed normally.
- Cultivation Target: skip absent or already-met Skill Materials rows instead of stopping when the row or weekly claims count is not shown.
- Echo YOLO detection: fall back to OpenVINO with a warning when `onnxruntime` is unavailable with `use_openvino` turned off, and configure DirectML session options and float32 preprocessing in `OnnxYolo8Detect`.

## v3.8.21 (2026-12-07)
- Updated ok-script to 3.0.19. Exported logs are now limited to the past 1 day and 20 MB, and log output runs off calling threads.
- Fixed enemy retargeting to wait briefly after pressing lock-on and check a fresh frame before retrying, avoiding repeated lock/unlock toggling and monthly-card check recursion.
- Fixed skill cooldown OCR misattributing values when recognized text spans across the Resonance Skill, Echo, and Resonance Liberation slot boundaries.

## v3.8.20 (2026-12-04)
- Updated ok-script to 3.0.18. Windows child sessions now support passwordless sign-in, use Pynput input, and keep the game window on top.
- Improved task description dialogs with better layout, scrolling for long text, and theme-aware rich-text and link display.

## v3.8.19 (2026-12-01)
- Open-world Echo farming now resumes after the party revives. Auto Dialog leaves the revival prompt available for recovery.
- Daily Task recognizes activity scores above 100. When Cultivation Target is selected, the task uses Tacet Suppression if the app is set to a language other than Simplified Chinese.
- Multi-account setup opens the account panel from the game’s title screen.
- Fixed the in-game mail screen being mistaken for the monthly card prompt.
- Updated ok-script to 3.0.17. Fixed an issue where the overlay could fail to appear, prevented nested Windows child sessions, and kept the window size set by `--resize` throughout the run.

## v3.8.18 (2026-11-27)
- Daily Task: added an optional "Use Echo Box for Daily Echo" setting (off by default) to use one Echo box from the Bag when daily activity is still below 100 and then claim daily rewards (Simplified Chinese, Traditional Chinese, and English game UI).
- Auto Combat: fixed Lily's Slumberland hand-off stalls, post-combat switches back to a sleeping Lily, alternate heavy-attack handling, and mid-switch Concerto spike / stale combat-check edge cases.
- “3.8 拉海洛方块·逆转”: bounded move search on four-tray stages with a 3-second time limit so move planning no longer hangs.

## v3.8.17 (2026-11-27)
- Child session: fixed the game view covering pop-ups and tooltips, more reliable reconnects, and the game is muted while the window is in the background (ok-script 3.0.15b2).

## v3.8.16 (2026-11-26)
- New option: run the PC game in a Windows child session, so tasks never move your own mouse or keyboard (ok-script 3.0.15b1, beta).
- Installers and portable archives are smaller.

## v3.8.15 (2026-11-25)
- Fixed repeated OCR errors and restored Simplified Chinese conversion when using the Traditional Chinese interface.
- Scheduled runs now exit if game login times out, and revive recovery gives waypoint travel more time to finish.
- Domain farming can re-enter from the Guidebook if Rechallenge fails to reach the next start prompt.
- Auto Combat reads the Concerto gauge more accurately and spends less time on stalled skill attempts and support swaps. Fixed an extra switch after Suisui's Resonance Skill.
- Auto Combat respects Lily's Slumberland timing when choosing who to switch in and preserves custom mouse button bindings during OCR hotkey detection.

## v3.8.14 (2026-11-24)

- Cloud game: frames are now read straight from the game's video stream instead of capturing the browser window, so capture keeps working while the browser is minimized (ok-script 3.0.13).
- Cloud game: starting again after a failed browser launch now works without restarting ok-ww (ok-script 3.0.12).
- When a task stops with an error, the screenshot is now saved even if the error came right after a wait, and goes to `screenshots/error/` named like `error_DailyTask_CannotFindException` (ok-script 3.0.11).
- “3.8 拉海洛方块·逆转” no longer saves a screenshot every time a placement preview misses; it still retries and logs a warning.

## v3.8.13 (2026-11-23)

- “3.8 拉海洛方块·逆转”: no longer crashes when a stage clears more blocks than predicted (explosive and faulty blocks).
- “3.8 拉海洛方块·逆转”: closes the mechanic manuals that appear over the board in the new stages, and recognizes boards with four piece trays.
- “3.8 拉海洛方块·逆转”: recognizes the board even when its top border sits a few pixels higher or lower.

## v3.8.12 (2026-11-22)

- Moved Daily Task back to the top of the task list.
- The command-line docs now start tasks by class name (for example `-t DailyTask -e`) instead of list position, and list the common task class names.

## v3.8.11 (2026-11-22)

- Publishes the v3.8.10 changes listed below; the v3.8.10 build was not released. No additional user-facing changes.

## v3.8.10 (2026-11-22)

- Added the manual task “Cultivation Resource Farm”, which follows the Guidebook cultivation target: it clears the echo set Nightmare Nest (no Waveplates), farms Resonator Ascension and Skill Materials first (respecting the 3 weekly Skill Material claims), then spends the remaining Waveplates on the echo set Tacet Suppression. Supports the Simplified Chinese game UI at 16:9 only.
- Added “Cultivation Target” to the Daily Task “Which to Farm” option; it farms with the Cultivation Resource Farm task settings.
- Added an Export Logs button to the Log tab (ok-script 3.0.10).

## v3.8.9 (2026-11-20)

- Fixed “3.8 GalGame” getting stuck on additional first-time tutorials, including the save-button prompt (`点击【档案存储】`), multi-page help popups (`「疲劳」`), and the commission-tab tutorial triggered while switching schedule tabs.

## v3.8.8 (2026-11-20)

- Fixed the “3.8 GalGame” task getting stuck on the first-time schedule rest tutorial (`执行【休息】类行为后，会【减少】疲劳`) and closing the save-management overlay (`档案管理`) if it blocks opening event reward pages.

## v3.8.7 (2026-11-20)

- Fixed the “3.8 GalGame” task failing to open or return from event reward pages during menu transitions.
- Updated Daily Task to run Nightmare Nest after stamina farming, claiming daily rewards first when Tacet Suppression rewards were collected.
- Improved Tacet Suppression to resume combat when the reward is not yet available during active combat, and to locate the Rechallenge button by text recognition with a fallback position.

## v3.8.6 (2026-11-20)

- Added the “3.8 GalGame” task under Daily Activities for the Simplified Chinese client. Start on the Second Solaris event page to advance the semester and claim available event rewards.

## v3.8.5 (2026-11-20)

- Added the Simplified Chinese Windows PC task “3.8 拉海洛方块·逆转” at the top of Daily Activities. Open the event stage list and keep the game in the foreground. The task attempts unlocked, uncleared difficulties and returns to the list after each clear.
- Supports both two-tray and three-tray boards, including the 4,500-point stage with fixed gray corner blocks. The task checks the placement preview before dropping each piece.
- Fixed recovery teleporting when overlapping map icons block the nearest waypoint. The task now tries other nearby waypoints.

## v3.8.5-beta.2 (2026-11-18)

- Maintenance release: updated GitHub release-note generation; no additional user-facing changes.

## v3.8.4 (2026-11-18)

- Restored cloud browser play at 1080p, with Edge preferred and corrected capture colors on HDR displays.
- Improved cloud combat target and health-bar detection, including long action bars and compressed low-health bars.
- Added recovery from cloud disconnect dialogs (errors 1020 and 4012).

## v3.8.3 (2026-11-15)

- Added Pynput as a selectable input method; PostMessage remains the default.

## v3.8.2 (2026-11-15)

- Updated text recognition to PP-OCRv6 small.

## v3.8.1 (2026-11-14)

- Fixed tasks started from the command line (`-t`/`-e`) not running after the game launches.
- Smoother dropdown menus and task list filtering.

## v3.8.0-beta.1 (2026-11-12)

- Added combat automation for Lily.
- Added Hiyuki's alternate skin recognition.
- Automatically dismiss optional Abyss character introductions when restarting a challenge.
- Show patch notes in the selected interface language, with English fallback.
- Added the standalone PyAppify update manager.

## v3.7.20 (2026-11-11)

- Added portable application archives.
- Limit update repositories to the 30 newest releases.
- Added per-account options in the integrated multi-account interface.
- Fixed issues with combat automation for Zani.
- Fixed issues with starting challenges from the team screen.
- Distribute portable releases without setup installers or code signing.

## v3.7.20-beta.8 (2026-11-11)

- Distribute portable releases without setup installers or code signing.

## v3.7.20-beta.7 (2026-11-11)

- Make China portable archives available through MirrorChyan.

## v3.7.20-beta.6 (2026-11-11)

- Added per-account options in the integrated multi-account interface.
- Fixed issues with combat automation for Zani.
- Fixed issues with starting challenges from the team screen.

## v3.7.20-beta.5 (2026-11-10)

- Limit update repositories to the 30 newest releases.

## v3.7.20-beta.4 (2026-11-10)

- Maintenance release; no additional user-facing changes recorded.

## v3.7.20-beta.3 (2026-11-10)

- Maintenance release; no additional user-facing changes recorded.

## v3.7.20-beta.2 (2026-11-10)

- Added portable application archives.

## v3.7.20-beta.1 (2026-11-06)

- Maintenance release; no additional user-facing changes recorded.

## v3.7.19 (2026-11-05)

- Maintenance release; no additional user-facing changes recorded.

## v3.7.18 (2026-11-04)

- Check for application updates only after the game exits.

## v3.7.17 (2026-11-04)

- Removed the legacy multi-account configuration tab.
- Removed sponsorship links.

## v3.7.16 (2026-11-04)

- Removed download and community links in the interface.
- Updated source installation instructions.

## v3.7.15 (2026-11-04)

- Removed the legacy character-code tab.

## v3.7.14 (2026-11-04)

- Improved character combat automation.
- Improved character recognition.
- Fixed issues with avoiding Heart Key interactions during auto-pickup.
- Updated download links.
- Added the Qt interface with grouped tasks and themed game icons.
- Updated the dialogue-skip icon.

## v3.7.14-beta.7 (2026-11-03)

- Updated the dialogue-skip icon.

## v3.7.14-beta.6 (2026-11-03)

- Maintenance release; no additional user-facing changes recorded.

## v3.7.14-beta.5 (2026-11-03)

- Maintenance release; no additional user-facing changes recorded.

## v3.7.14-beta.4 (2026-11-03)

- Maintenance release; no additional user-facing changes recorded.

## v3.7.14-beta.3 (2026-11-03)

- Added the Qt interface with grouped tasks and themed game icons.

## v3.7.14-beta.2 (2026-11-01)

- Updated download links.

## v3.7.14-beta.1 (2026-11-01)

- Improved character combat automation.
- Improved character recognition.
- Fixed issues with avoiding Heart Key interactions during auto-pickup.

## v3.7.13 (2026-10-30)

- Added automatically challenging the Tacet Elimination finale for a higher score.
- Fixed issues with Abyss combat detection after the start prompt disappears.

## v3.7.13-beta.1 (2026-10-29)

- Fixed issues with Abyss combat detection after the start prompt disappears.

## v3.7.12 (2026-10-28)

- Added Tacet Elimination automation.
- Fixed issues with Suisui's HUD recognition on ultrawide displays.
- Fixed issues with resetting one-time combat tasks before restarting.
- Fixed issues with avoiding Heart Key interactions during auto-pickup.
- Added viewing team descriptions after import.
- Added detecting and exporting the current team.
- Improved combat automation for Roccia.

## v3.7.12-beta.2 (2026-10-28)

- Fixed issues with resetting one-time combat tasks before restarting.
- Fixed issues with avoiding Heart Key interactions during auto-pickup.
- Added viewing team descriptions after import.
- Added detecting and exporting the current team.
- Improved combat automation for Roccia.

## v3.7.12-beta.1 (2026-10-27)

- Added Tacet Elimination automation.
- Fixed issues with Suisui's HUD recognition on ultrawide displays.

## v3.7.11 (2026-10-25)

- Added automatic game asset-quality detection.
- Fixed issues with damage-dealer selection in teams with two healers.
- Added separate task settings for each account.
- Added combat automation for Lingyang, Aalto, Lumi, Yangyang.
- Fixed issues with tinted skip icons and ultrawide quest confirmations.

## v3.7.11-beta.3 (2026-10-25)

- Fixed issues with tinted skip icons and ultrawide quest confirmations.

## v3.7.11-beta.2 (2026-10-24)

- Added separate task settings for each account.
- Added combat automation for Lingyang, Aalto, Lumi, Yangyang.

## v3.7.11-beta.1 (2026-10-23)

- Maintenance release; no additional user-facing changes recorded.

## v3.7.10 (2026-10-23)

- Maintenance release; no additional user-facing changes recorded.

## v3.7.9 (2026-10-23)

- Fixed issues with Workshop access errors and obsolete download links.

## v3.7.8 (2026-10-23)

- Updated the custom team Workshop.

## v3.7.7 (2026-10-22)

- Added combat automation for Suoming.

## v3.7.6 (2026-10-21)

- Added HDR and Auto HDR capture methods.
- Improved releasing Buling's enhanced heavy attack according to the divination bar.
- Fixed issues with resetting auto-combat state after disabling or restarting.
- Updated translated character and task labels.
- Improved healer field time and switch priority.
- Added scrolling long team descriptions.

## v3.7.5 (2026-10-08)

- Improved centering the camera before moving to collect Echoes.
- Fixed issues with Aemeath taking the field without an Intro in two-support teams.
- Fixed issues with Mornye's airborne state being mistaken for a knockback.
- Improved combat targeting, cooldown checks, and switching.
- Improved combat automation for Hsin.

## v3.7.4 (2026-10-05)

- Fixed issues with 4-cost boss farming.
- Added combat automation for Rover's Electro form.
- Fixed issues with Echo-per-hour statistics after daily tasks.

## v3.7.3 (2026-10-03)

- Updated batch Echo upgrading.
- Fixed issues with resuming farming after character death.
- Added direct teleportation to special Nightmare bosses.
- Fixed issues with Nightmare settlement farming.

## v3.7.2 (2026-10-03)

- Maintenance release; no additional user-facing changes recorded.

## v3.7.1 (2026-10-01)

- Updated configured game launch arguments.
- Updated Tacet Field farming.
- Added combat automation for Hsin.

## v3.7.0 (2026-10-01)

- Updated compatibility with game version 3.7.
- Fixed issues with multi-account login and switching.
- Fixed issues with combat automation for Ciaccona.
- Added switching between imported and built-in team code.
- Fixed issues with dialogue confirmation button detection.
- Added browsing, searching, and importing Workshop teams.
- Fixed issues with completion status after all accounts finish daily tasks.

## v3.6.9-beta.1 (2026-09-25)

- Fixed issues with dialogue confirmation button detection.
- Added browsing, searching, and importing Workshop teams.
- Fixed issues with completion status after all accounts finish daily tasks.

## v3.6.8 (2026-09-11)

- Added combat automation for JingRan.
- Updated combat automation for Zani, Phoebe, Rover.

## v3.6.7 (2026-09-06)

- Improved combat automation for Lucy, Rebecca, Mornye.
- Fixed issues with opening and navigating the Guidebook.
- Improved avoiding unwanted mouse movement.
- Added combat automation for Lingyang.
- Added character recognition.
- Improved automatic login.

## v3.6.7-beta.2 (2026-09-05)

- Added combat automation for Lingyang.
- Added character recognition.

## v3.6.7-beta.1 (2026-08-29)

- Improved combat automation for Lucy, Rebecca, Mornye.
- Fixed issues with opening and navigating the Guidebook.
- Improved avoiding unwanted mouse movement.

## v3.6.6 (2026-08-27)

- Fixed issues with Workshop team URL handling.

## v3.6.6-beta.1 (2026-08-25)

- Fixed issues with Workshop team URL handling.

## v3.6.5 (2026-08-24)

- Fixed issues with opening and navigating the Guidebook.
- Improved combat automation for Qingxiao, Zani, Phoebe, Rover.

## v3.6.4 (2026-08-21)

- Maintenance release; no additional user-facing changes recorded.

## v3.6.3 (2026-08-21)

- Maintenance release; no additional user-facing changes recorded.

## v3.6.2 (2026-08-20)

- Maintenance release; no additional user-facing changes recorded.

## v3.6.1 (2026-08-20)

- Maintenance release; no additional user-facing changes recorded.

## v3.6.0 (2026-08-20)

- Updated compatibility with game version 3.6.
- Added combat automation for Qingxiao.
- Improved custom team management.
- Added deleting custom teams.
- Fixed issues with unreadable custom team folders.
- Fixed issues with Rover's Aero form initialization.
- Updated batch Echo merging.
- Improved starting challenges from the team screen.

## v3.5.32 (2026-08-18)

- Added the custom team Workshop.
- Added retrying Nightmare settlements when an Echo is not collected.
- Updated download links.
- Improved custom team management.
- Fixed issues with startup failures caused by missing DLLs.

## v3.5.32-beta.2 (2026-08-18)

- Improved custom team management.

## v3.5.32-beta.1 (2026-08-18)

- Added the custom team Workshop.
- Added retrying Nightmare settlements when an Echo is not collected.
- Updated download links.

## v3.5.31 (2026-08-17)

- Updated the launcher.
- Fixed issues with application startup.

## v3.5.30 (2026-08-17)

- Improved the application interface.

## v3.5.29 (2026-08-17)

- Stop checking for updates through the legacy launcher.

## v3.5.28 (2026-08-17)

- Added level-90 weekly boss selection.
- Improved combat automation for Zani, Phoebe, Rover.
- Added Echo upgrading at multiple resolutions.
- Added Echo merging on 21:9 displays.
- Fixed issues with Aemeath getting stuck waiting for a healer Intro.
- Added custom tasks enabled by default.
- Updated download links.
- Updated source installation instructions.
- Improved combat automation for Zani, Phoebe.
- Improved the portable download size.
- Added the website link in the launcher.

## v3.5.28-beta.9 (2026-08-16)

- Added the website link in the launcher.

## v3.5.28-beta.8 (2026-08-16)

- Improved the portable download size.

## v3.5.28-beta.7 (2026-08-16)

- Maintenance release; no additional user-facing changes recorded.

## v3.5.28-beta.6 (2026-08-16)

- Maintenance release; no additional user-facing changes recorded.

## v3.5.28-beta.5 (2026-08-10)

- Improved combat automation for Zani, Phoebe.

## v3.5.28-beta.4 (2026-08-09)

- Added custom tasks enabled by default.
- Updated download links.
- Updated source installation instructions.

## v3.5.28-beta.3 (2026-08-08)

- Fixed issues with Aemeath getting stuck waiting for a healer Intro.

## v3.5.28-beta.2 (2026-08-08)

- Maintenance release; no additional user-facing changes recorded.

## v3.5.28-beta.1 (2026-08-08)

- Added level-90 weekly boss selection.
- Improved combat automation for Zani, Phoebe, Rover.
- Added Echo upgrading at multiple resolutions.
- Added Echo merging on 21:9 displays.

## v3.5.27 (2026-08-06)

- Added Garden automation on ultrawide displays.
- Improved combat automation for Aemeath, Denia, Chisa.
- Improved combat automation for Aemeath, Denia, Suisui.
- Added switching to a healer before combat.

## v3.5.27-beta.5 (2026-08-05)

- Maintenance release; no additional user-facing changes recorded.

## v3.5.27-beta.4 (2026-08-05)

- Maintenance release; no additional user-facing changes recorded.

## v3.5.27-beta.3 (2026-08-05)

- Added Garden automation on ultrawide displays.
- Improved combat automation for Aemeath, Denia, Chisa.
- Improved combat automation for Aemeath, Denia, Suisui.
- Added switching to a healer before combat.

## v3.5.26-beta.1 (2026-08-04)

- Added Garden automation on ultrawide displays.
- Improved combat automation for Aemeath, Denia, Chisa.

## v3.5.25 (2026-08-03)

- Improved combat automation for Suisui.
- Added 21:9 display support.
- Improved 21:9 display support.
- Added login on 21:9 displays.
- Fixed issues with Aemeath heavy-attack loops caused by long character-switch presses.
- Improved combat automation for Yangyang's new form.
- Improved the application interface.

## v3.5.25-beta.11 (2026-08-02)

- Improved combat automation for Yangyang's new form.

## v3.5.25-beta.10 (2026-08-02)

- Fixed issues with Aemeath heavy-attack loops caused by long character-switch presses.

## v3.5.25-beta.9 (2026-08-02)

- Maintenance release; no additional user-facing changes recorded.

## v3.5.25-beta.8 (2026-08-02)

- Added login on 21:9 displays.

## v3.5.25-beta.7 (2026-08-01)

- Maintenance release; no additional user-facing changes recorded.

## v3.5.25-beta.6 (2026-08-01)

- Improved 21:9 display support.

## v3.5.25-beta.5 (2026-07-31)

- Maintenance release; no additional user-facing changes recorded.

## v3.5.25-beta.4 (2026-07-31)

- Improved combat automation for Suisui.
- Added 21:9 display support.

## v3.5.24-beta.3 (2026-07-31)

- Maintenance release; no additional user-facing changes recorded.

## v3.5.24-beta.2 (2026-07-31)

- Added 21:9 display support.

## v3.5.24-beta.1 (2026-07-30)

- Improved combat automation for Suisui.

## v3.5.23 (2026-07-30)

- Improved combat automation for Suisui.
- Improved combat automation for Yangyang's new form.

## v3.5.22 (2026-07-30)

- Fixed issues with Tacet Field farming.

## v3.5.21 (2026-07-30)

- Fixed issues with combat automation for Yangyang's new form.
- Added combat automation for Suisui.
- Improved combat automation for Suisui.
- Improved Nightmare Nest farming.

## v3.5.20 (2026-07-29)

- Maintenance release; no additional user-facing changes recorded.

## v3.5.19 (2026-07-27)

- Fixed issues with popups blocking challenge entry.
- Added reporting invalid daily task settings.
- Fixed issues with the weekly Garden task.
- Removed the old automatic roguelike task.

## v3.5.19-beta.1 (2026-07-26)

- Fixed issues with popups blocking challenge entry.
- Added reporting invalid daily task settings.

## v3.5.18 (2026-07-26)

- Updated the launcher.
- Improved daily task execution.

## v3.5.17 (2026-07-25)

- Maintenance release; no additional user-facing changes recorded.

## v3.5.16 (2026-07-25)

- Added launching the game on the app's first run.

## v3.5.15 (2026-07-25)

- Added 4-cost boss farming after daily tasks.
- Run Nightmare Nests before spending daily stamina.
- Fixed issues with Nightmare Nest farming.

## v3.5.15-beta.2 (2026-07-24)

- Run Nightmare Nests before spending daily stamina.

## v3.5.15-beta.1 (2026-07-24)

- Added 4-cost boss farming after daily tasks.

## v3.5.14 (2026-07-24)

- Added automatically merging over 1,000 discarded Echoes.

## v3.5.13 (2026-07-24)

- Fixed issues with the application icon in the launcher.

## v3.5.12 (2026-07-23)

- Added the application icon in the launcher.

## v3.5.11 (2026-07-23)

- Improved exiting Nightmare instances after the daily Echo target is met.
- Fixed issues with combat automation for Phoebe, Zani.
- Updated character form and variant names.
- Fixed issues with dialogue and quest skipping.
- Fixed issues with daily farming with less than 240 stamina.
- Improved the application interface.
- Fixed issues with character form and variant names.
- Improved the weekly Garden task.

## v3.5.11-beta.3 (2026-07-22)

- Improved exiting Nightmare instances after the daily Echo target is met.
- Fixed issues with combat automation for Phoebe, Zani.
- Updated character form and variant names.
- Fixed issues with dialogue and quest skipping.
- Fixed issues with daily farming with less than 240 stamina.
- Improved the application interface.

## v3.5.10-beta.2 (2026-07-22)

- Fixed issues with dialogue and quest skipping.
- Fixed issues with daily farming with less than 240 stamina.

## v3.5.10-beta.1 (2026-07-20)

- Improved exiting Nightmare instances after the daily Echo target is met.
- Fixed issues with combat automation for Phoebe, Zani.
- Updated character form and variant names.

## v3.5.9 (2026-07-18)

- Improved combat automation for Zani, Phoebe, Shorekeeper.

## v3.5.8 (2026-07-17)

- Improved teleporting directly to a selected 4-cost boss.
- Improved Nightmare Nest farming.

## v3.5.7 (2026-07-14)

- Fixed issues with Nightmare Nest farming.

## v3.5.6 (2026-07-14)

- Updated Nightmare Nest farming.
- Updated Nightmare settlement farming.

## v3.5.5 (2026-07-12)

- Improved starting challenges from the team screen.

## v3.5.4 (2026-07-12)

- Added game 3.5 character skin recognition.

## v3.5.3 (2026-07-12)

- Added signed Windows executables.

## v3.5.2 (2026-07-11)

- Improved opening and navigating the Guidebook.
- Improved starting challenges from the team screen.
- Fixed issues with character recognition.

## v3.5.1 (2026-07-11)

- Updated Nightmare Nest farming.
- Updated translated character and task labels.
- Improved automatic login.

## v3.5.0 (2026-07-10)

- Added combat automation for Yangyang's new form.
- Updated Tacet Field farming.
- Fixed issues with using stored stamina.
- Improved returning from a failed Garden challenge.
- Improved character switching.

## v3.4.18-beta.1 (2026-07-07)

- Improved returning from a failed Garden challenge.
- Improved character switching.

## v3.4.17 (2026-07-01)

- Improved combat automation for Hiyuki, Lucilla, Verina, Lucy, Rebecca.
- Fixed issues with combat automation for Zani, Phoebe.
- Fixed issues with the weekly Garden task.

## v3.4.16 (2026-06-30)

- Improved daily task navigation.
- Improved the weekly Garden task.

## v3.4.15 (2026-06-28)

- Fixed issues with multi-account login and switching.
- Improved combat automation for Hiyuki, Lucilla.

## v3.4.14 (2026-06-26)

- Fixed issues with combat automation for Rebecca.
- Improved combat automation for Verina.

## v3.4.13 (2026-06-25)

- Fixed issues with incorrect combat detection while climbing.
- Improved the weekly Garden task.

## v3.4.12 (2026-06-25)

- Fixed issues with combat automation for Lynae.
- Improved combat automation for Hiyuki, Lucilla.
- Fixed issues with Garden reward selection.

## v3.4.11 (2026-06-24)

- Improved the weekly Garden task.
- Improved opening the map before revival teleportation.
- Improved combat automation for Lynae, Buling.
- Updated translated character and task labels.

## v3.4.10 (2026-06-22)

- Added combat automation for Rebecca.
- Improved combat automation for Lucy, Lucilla.
- Fixed issues with character utility hotkey settings.

## v3.4.10-beta.1 (2026-06-21)

- Added combat automation for Rebecca.
- Improved combat automation for Lucy, Lucilla.

## v3.4.9 (2026-06-21)

- Fixed issues with combat-state detection.
- Updated translated character and task labels.

## v3.4.8 (2026-06-19)

- Improved combat automation for Lucilla.
- Improved character switching.
- Improved combat automation for Lucilla, Hiyuki.
- Added a configurable Guidebook hotkey.
- Fixed issues with Nightmare Nest farming.
- Fixed issues with the weekly Garden task.
- Fixed issues with opening the map before revival teleportation.
- Added combat automation for Lucy.
- Improved character combat automation.
- Fixed issues with character recognition.

## v3.4.8-beta.4 (2026-06-18)

- Fixed issues with the weekly Garden task.
- Fixed issues with opening the map before revival teleportation.

## v3.4.8-beta.3 (2026-06-18)

- Added a configurable Guidebook hotkey.
- Fixed issues with Nightmare Nest farming.

## v3.4.8-beta.2 (2026-06-18)

- Improved character switching.
- Improved combat automation for Lucilla, Hiyuki.

## v3.4.8-beta.1 (2026-06-18)

- Improved combat automation for Lucilla.

## v3.4.7 (2026-06-16)

- Fixed issues with Tacet Field farming.
- Fixed issues with daily task execution.
- Added combat automation for Lucilla.
- Fixed issues with resuming farming after character death.
- Fixed issues with opening and navigating the Guidebook.
- Added the weekly Garden task.
- Updated in-game message skipping.
- Added remembering the selected character-code mode.
- Improved combat automation for Aemeath, Hiyuki.
- Improved combat automation for Phrolova, Shorekeeper.
- Added combat automation for Lucilla.
- Improved combat automation for Verina, Cartethyia, Lynae.
- Added spending remaining stamina after daily tasks.

## v3.4.7-beta.9 (2026-06-16)

- Added spending remaining stamina after daily tasks.

## v3.4.7-beta.8 (2026-06-16)

- Added combat automation for Lucilla.
- Improved combat automation for Verina, Cartethyia, Lynae.

## v3.4.7-beta.7 (2026-06-15)

- Added the weekly Garden task.
- Improved combat automation for Phrolova, Shorekeeper.

## v3.4.7-beta.6 (2026-06-15)

- Updated in-game message skipping.
- Added remembering the selected character-code mode.
- Improved combat automation for Aemeath, Hiyuki.

## v3.4.7-beta.5 (2026-06-14)

- Improved the weekly Garden task.

## v3.4.7-beta.4 (2026-06-14)

- Added the weekly Garden task.

## v3.4.7-beta.3 (2026-06-14)

- Fixed issues with opening and navigating the Guidebook.

## v3.4.7-beta.2 (2026-06-14)

- Added combat automation for Lucilla.
- Fixed issues with resuming farming after character death.

## v3.4.7-beta.1 (2026-06-12)

- Fixed issues with Tacet Field farming.
- Fixed issues with daily task execution.

## v3.4.6 (2026-06-11)

- Automatically close the launcher after the app starts.

## v3.4.5-beta.2 (2026-06-11)

- Automatically close the launcher after the app starts.

## v3.4.5-beta.1 (2026-06-11)

- Automatically close the launcher after the app starts.

## v3.4.4 (2026-06-10)

- Maintenance release; no additional user-facing changes recorded.

## v3.4.3 (2026-06-10)

- Fixed issues with daily task execution.

## v3.4.2 (2026-06-09)

- Fixed issues with daily activity reward collection.

## v3.4.1 (2026-06-09)

- Fixed issues with daily task execution.
- Fixed issues with challenge teleportation.
- Updated opening and navigating the Guidebook.

## v3.4.0 (2026-06-09)

- Updated compatibility with game version 3.4.
- Updated opening and navigating the Guidebook.
- Fixed issues with Global-server login windows.

## v3.3.81-beta.1 (2026-06-06)

- Fixed issues with Global-server login windows.

## v3.3.80 (2026-06-06)

- Maintenance release; no additional user-facing changes recorded.

## v3.3.79 (2026-06-06)

- Maintenance release; no additional user-facing changes recorded.

## v3.3.78 (2026-06-06)

- Maintenance release; no additional user-facing changes recorded.

## v3.3.77 (2026-06-06)

- Maintenance release; no additional user-facing changes recorded.

## v3.3.76 (2026-06-06)

- Maintenance release; no additional user-facing changes recorded.

## v3.3.75 (2026-06-06)

- Fixed issues with Global-server login windows.
- Fixed issues with daily task execution.
- Updated the launcher.
- Improved the custom character-code editor.
- Improved translated character and task labels.
- Fixed issues with teleportation during double-reward events.
- Fixed issues with startup when the PATH environment variable is missing.

## v3.3.75-beta.6 (2026-06-05)

- Fixed issues with startup when the PATH environment variable is missing.

## v3.3.75-beta.5 (2026-06-05)

- Maintenance release; no additional user-facing changes recorded.

## v3.3.75-beta.4 (2026-06-05)

- Improved the custom character-code editor.
- Improved translated character and task labels.
- Fixed issues with teleportation during double-reward events.

## v3.3.75-beta.3 (2026-06-05)

- Updated the launcher.

## v3.3.75-beta.2 (2026-06-05)

- Fixed issues with daily task execution.

## v3.3.75-beta.1 (2026-06-05)

- Fixed issues with Global-server login windows.

## v3.3.74 (2026-06-05)

- Updated signed Windows executables.

## v3.3.73 (2026-06-04)

- Added signed Windows executables.

## v3.3.72 (2026-06-03)

- Maintenance release; no additional user-facing changes recorded.

## v3.3.71 (2026-06-03)

- Added the custom character-code editor.

## v3.3.70 (2026-06-03)

- Maintenance release; no additional user-facing changes recorded.

## v3.3.69 (2026-06-01)

- Improved combat automation for Chisa.
- Improved the application interface.

## v3.3.68 (2026-06-01)

- Fixed issues with the semi-automatic roguelike task.

## v3.3.67 (2026-06-01)

- Fixed issues with automatic login.
- Improved daily task execution.

## v3.3.66 (2026-05-31)

- Fixed issues with monthly pass reward handling.
- Fixed issues with automatic login.

## v3.3.65 (2026-05-30)

- Fixed issues with combat automation for Hiyuki.
- Improved 4-cost boss farming.

## v3.3.64 (2026-05-30)

- Maintenance release; no additional user-facing changes recorded.

## v3.3.63 (2026-05-30)

- Updated the launcher.

## v3.3.62 (2026-05-30)

- Maintenance release; no additional user-facing changes recorded.

## v3.3.61 (2026-05-30)

- Added displaying update notes.

## v3.3.60 (2026-05-30)

- Fixed issues with daily task navigation.
- Improved combat automation for Iuno.
- Fixed issues with exiting after daily tasks.

## v3.3.59 (2026-05-28)

- Improved combat automation for Lynae.

## v3.3.58 (2026-05-28)

- Fixed issues with combat automation for Phrolova.

## v3.3.57 (2026-05-28)

- Fixed issues with character switching.
- Improved combat targeting, cooldown checks, and switching.

## v3.3.56 (2026-05-26)

- Maintenance release; no additional user-facing changes recorded.

## v3.3.55 (2026-05-26)

- Maintenance release; no additional user-facing changes recorded.

## v3.3.54 (2026-05-26)

- Improved combat automation for Phrolova.

## v3.3.53 (2026-05-26)

- Fixed issues with application startup.

## v3.3.52 (2026-05-26)

- Added hiding the game UID in Settings.

## v3.3.51 (2026-05-25)

- Updated NVIDIA graphics settings guidance.
- Fixed issues with Nightmare Nest farming.

## v3.3.50 (2026-05-24)

- Updated NVIDIA graphics settings guidance.
- Improved character combat automation.

## v3.3.49 (2026-05-24)

- Improved character combat automation.
- Fixed issues with Nameless Explorer boss farming.

## v3.3.48 (2026-05-24)

- Added teleporting directly to a selected 4-cost boss.
- Added grouped daily task options.
- Improved challenge teleportation.
- Improved combat automation for Aemeath.
- Improved combat automation for Aemeath, Denia, Chisa.

## v3.3.47-beta.1 (2026-05-23)

- Added teleporting directly to a selected 4-cost boss.
- Added grouped daily task options.
- Improved challenge teleportation.
- Improved combat automation for Aemeath.

## v3.3.46 (2026-05-22)

- Fixed issues with character combat automation.

## v3.3.45 (2026-05-22)

- Improved character combat automation.
- Added resuming farming after character death.

## v3.3.44 (2026-05-22)

- Fixed issues with character combat automation.

## v3.3.43 (2026-05-21)

- Fixed issues with character combat automation.

## v3.3.42 (2026-05-21)

- Updated character switching.

## v3.3.41 (2026-05-21)

- Added combat automation for Denia.

## v3.3.40 (2026-05-21)

- Maintenance release; no additional user-facing changes recorded.

## v3.3.39 (2026-05-21)

- Fixed issues with resuming paused tasks and exporting logs.

## v3.3.38 (2026-05-20)

- Improved multi-account daily tasks.
- Improved batch Echo upgrading.

## v3.3.37 (2026-05-20)

- Added multi-account login and switching.
- Improved UI navigation and graphics-filter guidance.

## v3.3.36 (2026-05-18)

- Improved multi-account daily tasks.

## v3.3.35 (2026-05-18)

- Maintenance release; no additional user-facing changes recorded.

## v3.3.34 (2026-05-18)

- Fixed issues with batch Echo upgrading.

## v3.3.33 (2026-05-17)

- Fixed issues with avoiding unwanted mouse movement.

## v3.3.32 (2026-05-17)

- Fixed issues with multi-account login and switching.

## v3.3.31 (2026-05-17)

- Fixed issues with missing recognition templates.

## v3.3.30 (2026-05-17)

- Improved multi-account daily tasks.

## v3.3.29 (2026-05-17)

- Fixed issues with multi-account daily tasks.
- Updated in-game message skipping.

## v3.3.28 (2026-05-16)

- Fixed issues with multi-account daily tasks.

## v3.3.27 (2026-05-15)

- Improved opening and navigating the Guidebook.

## v3.3.26 (2026-05-14)

- Fixed issues with using stored stamina.
- Updated teleportation during double-reward events.

## v3.3.25 (2026-05-13)

- Fixed issues with resuming farming after character death.
- Improved combat automation for Phoebe, Roccia.

## v3.3.23 (2026-05-09)

- Fixed issues with Nameless Explorer boss farming.

## v3.3.22 (2026-05-09)

- Fixed issues with using stored stamina.

## v3.3.21 (2026-05-08)

- Added pausing after a successful Echo upgrade.
- Added switching to a healer after boss fights.

## v3.3.20 (2026-05-08)

- Maintenance release; no additional user-facing changes recorded.

## v3.3.19 (2026-05-08)

- Improved combat automation for Cartethyia.

## v3.3.18 (2026-05-07)

- Improved multi-account daily tasks.
- Improved combat automation for Mornye, Hiyuki, Sigrika.
- Updated download links.

## v3.3.17 (2026-05-06)

- Fixed issues with Nightmare Nest farming.

## v3.3.16 (2026-05-06)

- Fixed issues with daily task execution.
- Fixed issues with challenge teleportation.

## v3.3.15 (2026-05-06)

- Added Mornye's alternate skin recognition.

## v3.3.14 (2026-05-04)

- Fixed issues with character heavy attacks.

## v3.3.13 (2026-05-04)

- Improved combat automation for Hiyuki.

## v3.3.12 (2026-05-04)

- Added combat automation for Hiyuki.
- Added graphics driver checks for GPU text recognition.

## v3.3.11 (2026-05-03)

- Fixed issues with switching characters after combat for Echo pickup.

## v3.3.10 (2026-05-03)

- Updated Nightmare Nest farming.

## v3.3.9 (2026-05-03)

- Updated batch Echo upgrading.

## v3.3.8 (2026-05-03)

- Fixed issues with text recognition.

## v3.3.7 (2026-05-03)

- Updated dialogue and quest skipping.
- Fixed issues with monthly pass reward handling.

## v3.3.6 (2026-05-02)

- Maintenance release; no additional user-facing changes recorded.

## v3.3.5 (2026-05-02)

- Fixed issues with batch Echo merging.

## v3.3.4 (2026-05-02)

- Fixed issues with multi-account login and switching.

## v3.3.3 (2026-04-30)

- Fixed issues with character heavy attacks.

## v3.3.2 (2026-04-30)

- Maintenance release; no additional user-facing changes recorded.

## v3.3.1 (2026-04-30)

- Updated compatibility with game version 3.3.

## v3.2.12 (2026-04-25)

- Updated download links.

## v3.2.11 (2026-04-23)

- Improved NPU text recognition.

## v3.2.10 (2026-04-21)

- Improved combat automation for Sigrika.

## v3.2.9 (2026-04-21)

- Fixed issues with multi-account login and switching.

## v3.2.8 (2026-04-14)

- Improved in-game message skipping.
- Updated Korean UI translations.

## v3.2.7 (2026-04-12)

- Added NPU driver update guidance.

## v3.2.6 (2026-04-12)

- Maintenance release; no additional user-facing changes recorded.

## v3.2.5 (2026-04-09)

- Added in-game message skipping.

## v3.2.4 (2026-04-08)

- Fixed issues with dialogue and quest skipping.

## v3.2.3 (2026-04-08)

- Improved batch Echo merging.
- Added Traditional Chinese Echo merging.

## v3.2.2 (2026-04-07)

- Fixed issues with trigger-task enable switches.

## v3.2.1 (2026-04-06)

- Maintenance release; no additional user-facing changes recorded.

## v3.2.0 (2026-04-06)

- Improved character recognition.

## v3.1.94 (2026-04-04)

- Removed cloud-gaming support.
- Fixed issues with challenge teleportation.
- Improved combat automation for Aemeath, Lynae, Mornye.

## v3.1.93 (2026-04-01)

- Improved multi-account login and switching.
- Improved combat automation for Luuk Herssen.

## v3.1.92 (2026-03-30)

- Fixed issues with combat automation for Sigrika.

## v3.1.91 (2026-03-30)

- Improved waiting for the game to restart after updates.
- Improved combat automation for Mornye.

## v3.1.90 (2026-03-26)

- Added exiting after daily tasks.
- Added separate task settings for each account.
- Improved automatic login.

## v3.1.89 (2026-03-24)

- Maintenance release; no additional user-facing changes recorded.

## v3.1.88 (2026-03-24)

- Fixed issues with automatic login.
- Added multi-account login and switching.

## v3.1.87 (2026-03-24)

- Fixed issues with combat-state detection.
- Improved Tacet Field reward collection.
- Improved combat targeting, cooldown checks, and switching.

## v3.1.86 (2026-03-23)

- Fixed issues with character combat automation.

## v3.1.85 (2026-03-23)

- Added Bilibili client login.

## v3.1.84 (2026-03-22)

- Added China-server login window interaction.

## v3.1.83 (2026-03-21)

- Fixed issues with Nightmare Nest farming.

## v3.1.82 (2026-03-20)

- Maintenance release; no additional user-facing changes recorded.

## v3.1.81 (2026-03-20)

- Fixed issues with Tacet Field farming.

## v3.1.80 (2026-03-20)

- Added combat automation for Sigrika.

## v3.1.79 (2026-03-20)

- Fixed issues with Tacet Field farming.
- Added scheduled task execution.
- Fixed issues with daily activity reward collection.

## v3.1.78 (2026-03-18)

- Updated download links.

## v3.1.77 (2026-03-18)

- Improved combat automation for Augusta.

## v3.1.76 (2026-03-18)

- Added Nameless Explorer boss farming.
- Improved automatic login.
- Improved challenge teleportation.

## v3.1.75 (2026-03-17)

- Fixed issues with Echo stat recognition and filtering.

## v3.1.74 (2026-03-17)

- Fixed issues with Echo stat recognition and filtering.

## v3.1.73 (2026-03-17)

- Improved batch Echo upgrading.
- Fixed issues with Tacet Field reward collection.
- Fixed issues with monthly pass reward handling.

## v3.1.72 (2026-03-16)

- Fixed issues with switching characters after combat for Echo pickup.
- Improved dialogue and quest skipping.

## v3.1.71 (2026-03-14)

- Fixed issues with Nightmare Nest farming.

## v3.1.70 (2026-03-13)

- Maintenance release; no additional user-facing changes recorded.

## v3.1.69 (2026-03-13)

- Improved combat automation for Aemeath, Lynae.

## v3.1.68 (2026-03-13)

- Improved combat automation for Aemeath, Lynae.

## v3.1.67 (2026-03-13)

- Updated monthly pass reward handling.

## v3.1.66 (2026-03-13)

- Updated monthly pass reward handling.
- Fixed issues with capture errors while the game window changes.

## v3.1.65 (2026-03-11)

- Improved NPU text recognition.
- Fixed issues with batch Echo upgrading.

## v3.1.63 (2026-03-10)

- Improved NPU text recognition.

## v3.1.62 (2026-03-09)

- Maintenance release; no additional user-facing changes recorded.

## v3.1.61 (2026-03-09)

- Added scheduled task execution.
- Updated translated character and task labels.
- Improved combat automation for Verina.

## v3.1.59 (2026-03-09)

- Added scheduled task execution.

## v3.1.58 (2026-03-09)

- Fixed issues with automatic Intel Ultra NPU selection.
- Improved combat automation for Chisa.

## v3.1.57 (2026-03-07)

- Fixed issues with NPU text recognition.
- Added combat automation for Chisa.

## v3.1.56 (2026-03-06)

- Maintenance release; no additional user-facing changes recorded.

## v3.1.55 (2026-03-06)

- Improved automatic Intel Ultra NPU selection.

## v3.1.54 (2026-03-05)

- Added automatic Intel Ultra NPU selection.

## v3.1.53 (2026-03-03)

- Show the Echo upgrading task only when the interface language is Chinese.

## v3.1.52 (2026-03-03)

- Improved opening and navigating the Guidebook.

## v3.1.51 (2026-03-02)

- Maintenance release; no additional user-facing changes recorded.

## v3.1.50 (2026-03-02)

- Fixed issues with combat automation for Augusta.

## v3.1.49 (2026-03-02)

- Improved combat targeting, cooldown checks, and switching.
- Improved combat automation for Aemeath.

## v3.1.48 (2026-03-02)

- Maintenance release; no additional user-facing changes recorded.

## v3.1.47 (2026-03-02)

- Fixed issues with combat targeting, cooldown checks, and switching.
- Fixed issues with Tacet Field farming.

## v3.1.46 (2026-03-01)

- Improved Levitator checks during combat.
- Fixed issues with combat automation for Shorekeeper, Verina.

## v3.1.45 (2026-02-28)

- Improved combat automation for Shorekeeper, Verina.

## v3.1.44 (2026-02-28)

- Added the Echo upgrade reminder to enable synchronized tuning.

## v3.1.43 (2026-02-28)

- Fixed issues with daily task execution.
- Fixed issues with 4-cost boss farming.

## v3.1.42 (2026-02-28)

- Improved daily task execution.
- Improved automatic login.
- Improved combat automation for Rover.

## v3.1.41 (2026-02-27)

- Improved combat automation for Lynae.

## v3.1.40 (2026-02-27)

- Maintenance release; no additional user-facing changes recorded.

## v3.1.39 (2026-02-27)

- Fixed issues with daily tasks getting stuck on the Convene screen.

## v3.1.38 (2026-02-27)

- Fixed issues with normal attacks continuing after combat.

## v3.1.37 (2026-02-27)

- Fixed issues with cloud-gaming support.

## v3.1.36 (2026-02-26)

- Improved Echo stat recognition and filtering.

## v3.1.35 (2026-02-26)

- Improved Echo critical-stat checks.

## v3.1.34 (2026-02-26)

- Fixed issues with remaining in the Echo inventory after an upgrade.

## v3.1.33 (2026-02-26)

- Added changing capture methods in Settings.

## v3.1.32 (2026-02-26)

- Maintenance release; no additional user-facing changes recorded.

## v3.1.31 (2026-02-26)

- Added combat automation for Luuk Herssen.

## v3.1.30 (2026-02-26)

- Added the debug application build.

## v3.1.29 (2026-02-25)

- Improved screen capture.

## v3.1.28 (2026-02-25)

- Fixed issues with normal attacks continuing after combat.

## v3.1.27 (2026-02-25)

- Improved character recognition.

## v3.1.26 (2026-02-25)

- Fixed issues with startup timeouts.

## v3.1.25 (2026-02-24)

- Fixed issues with startup with background mute and no audio device.

## v3.1.24 (2026-02-24)

- Fixed issues with startup timeouts.
- Improved dialogue and quest skipping.

## v3.1.23 (2026-02-24)

- Fixed issues with character recognition.

## v3.1.22 (2026-02-24)

- Improved Echo critical-stat checks.

## v3.1.21 (2026-02-24)

- Improved batch Echo merging.
- Updated Echo stat recognition and filtering.
- Fixed issues with normal attacks continuing after combat.
- Fixed issues with batch Echo upgrading.

## v3.1.20 (2026-02-23)

- Fixed issues with normal attacks continuing after combat.

## v3.1.19 (2026-02-19)

- Updated combat automation for Mornye.
- Fixed issues with daily task execution.

## v3.1.18 (2026-02-18)

- Added HDR capture for cloud gaming.

## v3.1.17 (2026-02-18)

- Fixed issues with cloud-gaming support.
- Improved stamina recognition and spending.

## v3.1.16 (2026-02-18)

- Added batch Echo main-stat changes.

## v3.1.15 (2026-02-18)

- Fixed issues with preserving locked Echoes during upgrades.

## v3.1.14 (2026-02-18)

- Fixed issues with preserving locked Echoes during upgrades.

## v3.1.13 (2026-02-18)

- Fixed issues with 4-cost boss farming.

## v3.1.12 (2026-02-17)

- Fixed issues with batch Echo upgrading.
- Improved daily task navigation.

## v3.1.11 (2026-02-16)

- Maintenance release; no additional user-facing changes recorded.

## v3.1.10 (2026-02-16)

- Improved healer field time and switch priority.
- Improved combat automation for Aemeath.

## v3.1.9 (2026-02-16)

- Improved combat automation for Aemeath.
- Improved healer field time and switch priority.
- Improved 4-cost boss farming.

## v3.1.8 (2026-02-15)

- Fixed issues with batch Echo merging.
- Fixed issues with combat automation for Aemeath.

## v3.1.7 (2026-02-15)

- Fixed issues with batch Echo upgrading.

## v3.1.6 (2026-02-15)

- Improved combat automation for Aemeath.

## v3.1.5 (2026-02-14)

- Improved combat automation for Aemeath.
- Updated combat automation for Mornye.

## v3.1.4 (2026-02-13)

- Improved combat automation for Aemeath.

## v3.1.3 (2026-02-13)

- Improved combat automation for Aemeath.

## v3.1.2 (2026-02-13)

- Improved combat automation for Aemeath, Mornye.

## v3.1.1 (2026-02-12)

- Improved batch Echo upgrading.

## v3.1.0 (2026-02-12)

- Added batch Echo upgrading.

## v3.0.35 (2026-02-12)

- Removed automatic utility-wheel switching.
- Improved avoiding unwanted mouse movement.
- Fixed issues with switching characters after combat for Echo pickup.

## v3.0.34 (2026-02-11)

- Improved combat-state detection.

## v3.0.33 (2026-02-11)

- Improved application startup.
- Improved switching characters after combat for Echo pickup.
- Improved Nightmare Nest farming.

## v3.0.32 (2026-02-11)

- Fixed issues with combat-state detection.

## v3.0.31 (2026-02-11)

- Added the light theme.
- Fixed issues with the launcher window appearing correctly.

## v3.0.30 (2026-02-11)

- Fixed issues with cloud-gaming support.

## v3.0.29 (2026-02-09)

- Improved combat automation for Aemeath.

## v3.0.28 (2026-02-08)

- Improved Nightmare Nest farming.

## v3.0.27 (2026-02-07)

- Updated Tacet Field farming.
- Improved combat automation for Lynae, Mornye.
- Improved Nightmare Nest farming.
- Improved combat-state detection.

## v3.0.26 (2026-02-06)

- Added combat automation for Aemeath.
- Improved combat automation for Chisa.
- Added automatic 16:9 window resizing.

## v3.0.25 (2026-01-30)

- Removed cloud-gaming support on older Windows versions.

## v3.0.24 (2026-01-30)

- Removed automatic 16:9 window resizing.

## v3.0.23 (2026-01-29)

- Maintenance release; no additional user-facing changes recorded.

## v3.0.22 (2026-01-29)

- Improved cloud-gaming support.
- Fixed issues with the launcher window appearing correctly.

## v3.0.21 (2026-01-21)

- Improved waiting for the game to restart after updates.

## v3.0.20 (2026-01-20)

- Fixed issues with stopping tasks during combat.

## v3.0.19 (2026-01-20)

- Improved combat-state detection.
- Improved combat interaction-key handling.
- Improved Nightmare Nest farming.
- Improved combat automation for Sanhua, Zani.
- Improved Resonance Liberation timing.

## v3.0.18 (2026-01-16)

- Improved switching characters after combat for Echo pickup.

## v3.0.17 (2026-01-16)

- Improved combat automation for Mornye.

## v3.0.16 (2026-01-15)

- Added combat automation for Mornye.

## v3.0.15 (2026-01-13)

- Improved switching characters after combat for Echo pickup.

## v3.0.14 (2026-01-11)

- Updated cloud-gaming instructions.

## v3.0.13 (2026-01-10)

- Added Hyvatia boss farming.
- Improved stamina recognition and spending.

## v3.0.12 (2026-01-09)

- Improved combat automation for Lupa.

## v3.0.11 (2026-01-08)

- Improved multi-monitor window handling.
- Improved automatic game restart after game updates.

## v3.0.10 (2026-01-07)

- Added automatic game restart after game updates.

## v3.0.9 (2026-01-07)

- Maintenance release; no additional user-facing changes recorded.

## v3.0.8 (2026-01-01)

- Improved combat interaction-key handling.
- Improved daily task execution.

## v3.0.7 (2025-12-29)

- Improved combat interaction-key handling.
- Added 15 Forgery Challenge runs.

## v3.0.6 (2025-12-29)

- Updated running Nightmare Nests before daily stamina tasks.

## v3.0.5 (2025-12-28)

- Fixed issues with Nightmare Nest farming.

## v3.0.4 (2025-12-28)

- Fixed issues with Nightmare Nest farming.

## v3.0.3 (2025-12-28)

- Fixed issues with Nightmare Nest farming.

## v3.0.2 (2025-12-27)

- Maintenance release; no additional user-facing changes recorded.

## v3.0.1 (2025-12-27)

- Improved Nightmare Nest farming.
- Improved Nightmare settlement farming.

## v3.0.0 (2025-12-27)

- Updated Nightmare Nests and settlements in the daily task group.
- Improved Nightmare Nest farming.
- Improved Nightmare settlement farming.
