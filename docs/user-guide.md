---
title: "Your first session"
weight: 30
---

# Your first session

**Goal:** save correct results, see the standings, and share them.

Before you begin, [install and start the tracker](getting-started.md). Keep its terminal open.

## 1. Choose what you are tracking

At the top of the dashboard, select **Tracker mode**:

- **Mogi Teams:** twelve players, grouped into teams.
- **Mogi FFA:** twelve players, scored individually.
- **Worldwides (WW):** your own finishing positions and VR. Follow the [WW guide](ww.md) instead.

The modes keep separate sessions. Stop capture and finish or cancel imports/uploads before switching.

## 2. Create a session

1. Open **Capture & review**.
2. Find **Sessions** and enter a name, such as `Friday practice`.
3. Select **Create new session**.

A session is one saved event. It has its own players and results. Creating one does not erase earlier sessions.

Your new session now appears in **Race history**. You can also create a session there, or expand an earlier session and choose **Load session** to return to it.

## 3. Get your results

Choose **one** route:

- **Live game:** [Connect OBS](obs.md#read-results-from-obs), then play a race.
- **Recording:** [Import a recording](#import-a-recording).
- **By hand:** [Enter a race manually](#enter-a-race-manually).

## 4. Check and confirm each race

When a result appears in **Capture & review**:

1. Compare its screenshot with the listed finishing order. Manual result editors keep
   course evidence above the results images, with finishing results nearest the entry fields.
2. Correct any misread names.
3. Select the same existing player for each person in later races.
4. Check that all **12 different players** appear once.
5. Select **Confirm identities and count points**.

### Partial screenshots and 11-player races

If only part of the finishing table is visible, the tracker can prefill the names and **actual positions it can prove**. For example, visible positions 9–11 go into slots 9–11, not slots 1–3. Unknown slots stay blank; it does not invent a missing player.

The review shows how many positions were observed. Capture keeps looking for a fuller screenshot of that race and updates untouched fields, while preserving names you typed or cleared and identities you explicitly chose. It does not combine different screenshots to guess a complete order.

For an 11-player race after a disconnect, review the detected eleven and select the disconnected player's identity in 12th yourself. For other missing rows, check your recording or screenshots. **All twelve distinct identities still need confirmation before points count.** Partial recognition is conservative: at least three aligned ranks and finishing-phase `+points` markers must be proven, so not every partial image will produce a review.

### Example: fix a misread name

The reader proposed **A Apple**, but this is the existing player **AApple**.
In **Player identity**, select **AApple** rather than creating a second player.
The original detected text remains visible so you can check the correction.

![Real app review row showing detected A Apple with existing AApple selected](images/name-review.png)

*Fictional example, cropped from the real review form. Check every row before confirming.*

**Pending results add no points.** A screenshot is a suggestion until you confirm it. Do not use the game's cumulative scores as the finishing order.

If a player disconnected, select their existing identity for their verified finishing row. If the screenshot is incomplete, check the recording or screenshots you took rather than guessing. The tracker saves evidence, but do not rely on it as your only record. **Keep taking screenshots of every race!**

### Experimental YOLO mode

YOLO mode is **off by default**. It automatically scores future detected results in **Mogi Teams and Mogi FFA**, including video imports. Worldwides is unchanged.

1. Stop capture and finish or cancel imports.
2. Open **Settings → Experimental → YOLO mode**.
3. Read the warning: **This mode is extremely likely to make mistakes. You will likely need to edit race history, teams, and names manually.**
4. Select **Confirm - yolo** to enable, or **Cancel** to leave it disabled.

The setting is remembered across restarts and shared by both Mogi modes. A **YOLO active** badge appears while viewing Mogi. Existing pending reviews still need manual confirmation. Disable the checkbox at any time: in-flight recognition is discarded and future results require review; already scored races stay scored.

YOLO still needs evidence of a finishing-results screen and at least one verified finishing position. Detected rows keep their proven positions; missing positions or unread names become `not-detected-fixme`. Each placeholder is a separate player, including across races—identical text never joins them. Only a unique exact existing name is matched automatically. New players start unassigned; set their teams yourself.

**Race history** labels these races **YOLO auto-confirmed**, even after edits. Use the saved screenshot and your own screenshots to correct the finishing order and select the right player IDs; renaming a placeholder alone does not merge it with an existing player. Corrections replace points rather than adding another race. After a result, capture waits for a recognized course intro before automatically recording the next race; a missed intro can mean a missed race.

## 5. Check the standings

Open **Standings**.

- In **Mogi Teams**, check the teams and player assignments. The first confirmed captured roster may group names by their first character; you can rename those teams or reassign players.
- In **Mogi FFA**, each player has their own total. No team setup is needed.

Each confirmed race awards **82 points** across the room. Twelve races award **984** before penalties. These totals are useful checks, not a limit on how many races you can save.

Scores are calculated from finishing positions, not the game’s displayed points. For an **11-player race after a disconnect**, put the disconnected player in **12th place** and enter the other eleven in finishing order. You do not need to add **+3, +2, or +1** manually; the tracker applies the normal position-based scoring. All twelve player identities are still required.

![Team standings with fictional example players](images/standings.png)

### Mark yourself and check Statistics

Click **Set as you** on your player row in **Standings**. Your row and your current team stand out on the dashboard and OBS browser overlay. This takes priority over manual highlights on every source, including the main highlight used by optional Discord presence. Click another player's button to switch, or **Clear You** to go back to the saved highlights.

**Statistics** starts with **Combined · Teams + FFA** across all Mogi sessions, regardless of the loaded folder. Choose **Teams only** or **FFA only** to separate the formats. **Loaded session** still shows every finisher in one room. Worldwides stays separate.

Check how many sessions have **You** marked. The course table counts all confirmed room races, including those where you aren’t marked. Your starts, podiums (first through third) and averages use only your confirmed finishes. Every start has equal weight, even when sessions differ in length. A dash means no finish. Corrections replace the previous result; penalties change points, not places.

### Sort courses and check your form

**Courses** starts with the most frequently raced courses. Select a column heading to sort, then select it again to reverse the order. **Your average** puts the lowest (best) average first. Courses with no personal finish stay at the bottom in either direction. In **Compare course averages**, select a player’s name to sort by their average or **Starts** for their race count.

For a ranking that accounts for how often you’ve played, turn off **Compare course averages** and select **Best overall**. Lower is better. Courses with fewer than five of your confirmed starts show a dash and stay at the bottom. The ranking gives your personal average across the selected scope the weight of ten extra starts on each course.

For example, if your overall average is 6th, averaging 2nd over five starts scores **4.67**. Averaging 3rd over twenty starts scores **4.00** and ranks higher. **Your average** still shows the actual results.

Select a course name in the table or use the dropdown under **Your course form**. The chart shows your confirmed finishes from oldest to newest, with first place at the top. Sessions run in start-time order; within each session, the chart follows your saved race order. **Last 10** zooms in on your ten most recent starts on that course. Missing a race doesn’t add a result.

The colored line shows the average of five consecutive starts. After ten starts, compare the last five with the first five. As you play more, you’ll also see the change from the previous five. For example, going from an average of 7.40 to 5.20 is **2.20 places better**. The summary uses the selected statistics scope even when the chart is zoomed in.

Extra spaces and cosmetic spelling differences in known course names are grouped in Statistics only. **Salty Salty Speedway** and **Salty Salty Speedway 2** are different courses. The names saved in Race history don’t change.

### Pick a course with friends

In **Statistics → Group picks**, select the friends you’re queuing with. You’re already included. The first suggestion is the best group score. Select a course to see your own recent form on it. The picks follow your Statistics scope.

Each player gets an equal vote, even if you have hundreds more starts. The tracker adjusts each person’s average using ten starts at their own overall average, then averages those scores. Lower is better. Each pick shows the actual averages and starts underneath. You don’t have to have played together.

You’ll see up to three courses with at least five confirmed starts **per person**. If none qualify, **Tentative picks** use courses everyone has played at least once. The tracker skips unknown course labels and won’t recommend a course by leaving someone out.

### Correct a course name across all Mogis

1. Select **Rename a course** in **Statistics** or **Settings → Migration**.
2. Choose the exact saved name, such as `Unknown course: DK Pass`. Capitalization and spaces matter. Choosing `Unknown course` does not match longer names that start with those words.
3. Pick a suggestion or type the replacement, then check the preview. The Teams and FFA counts include pending races. This covers **all Mogi sessions**, even when Statistics shows only one session. If any matching race should keep its name, cancel and edit individual races in **Race history** instead.
4. Select **Rename** with the displayed race count. If the matches have changed, reopen the dialog to review them again.

This changes saved history, not future captures, scores or Worldwides. Renaming to an existing title combines the names. A reverse rename would affect the original races under that title too.

### Mark many sessions at once

1. Open **Settings → Migration**, or click **Mark players across sessions** in Statistics. No need to load or switch folders.
2. Choose **You**. Set a display name if you want one instead of “You”. It won’t rename anyone in race history, Standings or OBS.
3. Type part of your in-game name, for example `avid`. This suggests **AVID** or **★ Avid** when only one name in that session contains the text. It won’t guess between two matches or replace saved or manually selected players.
4. Review the rows. Use **Only changes and matches to review** to narrow a long list. Pick a different name manually for an alias, or **Not marked** to skip or clear a row. If a player already belongs to someone else, clear the other selection first.
5. Click **Save selections**. Typing alone never changes your data. If another tab edited the rosters, use **Reload list** and check your choices again.

### Compare with friends

Choose **+ Add friend** under **Settings → Migration**. Give them a display name, search for a fragment like `happy` and select any other aliases by hand. Save, then repeat for as many friends as you like. To link new sessions later, select that same friend from **Person**. **Remove friend** clears their selections across all sessions, not the race results.

**Mark friend** in Standings still works for a single folder. Link those rows to a named friend in Migration to combine them. Identically spelled names alone never link two players. **Unmark friend** clears only that session’s link. Friends are not shown on the OBS overlay.

In **Statistics → Courses**, turn on **Compare course averages** to see each friend’s average finish and starts on each course. This works even if you haven’t marked yourself. Each column counts that player’s own races. Turn it off to return to room race counts and your personal results.

With your own row marked, **Head-to-head** shows how often you finished ahead (**W**) or behind (**L**), the number of shared starts and both average finishes. Expand a friend’s name to see the breakdown by course. Only confirmed races you both entered count. Missing a race isn’t a loss.

With multiple friends, use **Sort friends by** to rank the list by name, shared starts, win rate, **Your avg.** or **Their avg.** Select the direction button to reverse it. Inside a friend’s table, select any column heading to sort their courses and select it again to reverse. **W–L** sorts by the share of races you won, not the number of wins. Sorting one table leaves the others alone.

For example, if you finish first ahead of a friend in second, then finish twelfth while a substitute takes their place, your course average is **6.50**. Your head-to-head record is **1–0** with averages of **1.00** and **2.00** because you raced together only once.

## Enter a race manually

1. In **Standings**, add the twelve players. For teams, add teams and assign each player.
2. Open **Race history → Manual race entry**.
3. Enter the course. You can leave recording and intro time blank if you do not need timestamps matched to a local recording.
4. Select **Create race for review**.
5. Enter all twelve players in finishing order.
6. Select **Confirm and count points**.

## Import a recording

1. Stop live capture and wait for it to finish.
2. Open **Videos → Import video**.
3. Choose the destination session folder.
4. Enter the recording's **Local video path**, or use the file picker.
5. Select your installed reader. Leave the sample interval at **0.5 seconds** to start.
6. Select **Import video for review**.
7. Review and confirm the captured mogi results as described above.

**Local video path** reads the original without copying it. The file picker copies the recording into the tracker, so it needs extra disk space. Neither method makes recognition perfect; check for missed races.

You can cancel an import. Results already found remain available to review.

## Fix a mistake

Open **Race history** and expand the session folder. **Collapse all** closes every session in the current tracker mode, including sessions hidden by the filter. Folder expansion is remembered in this browser; collapsing does not discard an open editor’s unsaved text.

If a race was entered out of sequence, choose **Race order (editable)**. Drag its handle onto the row it should occupy, or choose **Move up** or **Move down**. The next PNG preview or download uses the saved sequence, from race 1 onward. Mogi charts and placement columns follow it; Worldwides graphs, recent-race stats and live VR changes calculated from the preceding recorded race do too. Moving a race does not edit its finishing positions, observed VR or recording timestamps.

- Use the race's result editor to correct the finishing order. Saving replaces the old score; it does not score the race twice.
- Use **Edit course / chapter** to fix a course name or timestamp.
- Use **Penalties** to deduct points from a participant without changing their finishing position.
- Use **Load session** before continuing an older event.

Avoid deleting a session just to start fresh. Create a new session instead.

## Share your results

**A picture of the standings**

Open **Race history**, expand the session, and select **View folder PNG** or **Download folder PNG**. The preview also offers **Copy image**. If copying fails, download the image instead.

Mogi Teams and FFA share the choice under **Settings → Mogi PNG graph**. **Cumulative net points** shows actual scores. **Points above/below average** shows how far ahead of or behind average pace each player or team is. In FFA, average pace is 82/12 (about 6.83) points per race: after three races, a player with 24 net points is 3.5 points above pace. In a 6v6, average pace is 41 points per team per race. The standings below the graph always show actual net points.

**An OBS overlay**

Follow [Show standings in OBS](obs.md#show-standings-in-obs). It updates as you confirm races.

**Video chapters**

Open **Timestamps**, select the recording by its session folder name, choose a format, and click **Download Timestamps**. Check the times against the video in **Race history → Edit course / chapter**.

- **Plain text (.txt)** lists known recording-relative times and course names. Unknown times are left out.
- **DaVinci Resolve markers (.edl)** places one blue, one-frame marker per race on an **exact 60 fps, non-drop-frame timeline starting at 01:00:00:00**. All races linked to the recording need a timestamp. If the download reports an invalid time or a course name containing a pipe or line break, correct it and download again.

The displayed source rate comes from OBS video settings or the imported video's decoder when available. It does not change the EDL timeline rate. If your destination timeline is 59.94 fps or another rate, use TXT instead.

To import the EDL, open the destination timeline in Resolve. In the Media Pool, right-click that timeline and choose **Timelines > Import > Timeline Markers from EDL**.

**Your own colors or icon**

Open **Settings → Make it yours**. Choose a palette, or create a theme using an image you are entitled to use. No decorative game artwork is included. For a migrated built-in theme, expand **Create or edit a theme** and choose **Edit selected theme**. **Restore built-in** removes its imported icon and restores the original palette without changing sessions.

Settings keeps themes first, followed by overlay settings, OBS text output and transparent browser overlay information. **Overlay & PNG font**, **Session backups** and **Experimental** start collapsed. Expand Experimental to find YOLO mode and the External vision endpoint.

## Finish for the day

1. Confirm the results you want to count.
2. Stop capture or wait for your import to finish.
3. Save your PNG or chapters if wanted.
4. Press **Ctrl+C** in the tracker's terminal.

Your sessions are saved locally. Next time, start the app and load the session you want. [Back up your data](data-and-backups.md) before updates or major changes.

[Need help?](troubleshooting.md) · [Detailed controls and behavior](technical/user-guide.md)

## Choose an overlay and PNG font

In **Settings**, expand **Overlay & PNG font**. Choose a local font, try your player names in **Preview text**, then select **Save font**. It applies to both the OBS browser overlay and future PNG exports, including FFA and Worldwides. **Reset to default** restores automatic Unicode fonts.

For your own font, copy a permitted `.ttf` or `.otf` file into `fonts/` inside the [tracker data folder](data-and-backups.md), then select **Reload fonts**. Fonts stay on your computer and are not included in the app.

Characters missing from the selected font use available fallback fonts. Install a Japanese-capable font such as Noto Sans CJK for Japanese names. If no installed font has a character, it may appear as a missing-glyph box; the saved name is unchanged. The preview uses your browser, so check the PNG preview too when choosing a new font.


## Course pictures

In **Settings → Make it yours**, expand **Course pictures**. Choose one or several PNG, JPEG or WebP files. Each must be at most **4 MiB**, **4096 pixels per side** and **16 megapixels**. Saved thumbnails are resized to fit 512 × 512 pixels without changing their aspect ratio; originals stay on your computer.

The batch list matches recognizable filenames such as `Acorn Heights.png` or `MKW_Acorn_Heights_Icon.png`, plus the old tracker’s exact coded filenames such as `track_081AH.png`. Check each course association before uploading. Unknown filenames stay pending until you enter a course name; missing track numbers are never guessed. You can also associate a picture with a custom course name. Existing pictures are replaced only after confirmation, and each file reports its own result.

Saved pictures appear alongside course names in capture/review, Race history, WW course statistics and PNG reports across all three modes. Names remain visible when a picture is missing. **Delete** removes only the saved picture, not race results. The transparent OBS overlay remains unchanged.

Pictures are local runtime data in `course-images.json` inside the tracker data folder. They are not bundled with the app or included in session-backup ZIPs. The display library allows 256 pictures within 32 MiB; this does not limit how many source assets the local migrator can retain.

### Suggested prompt for downloading pictures

For an AI assistant with browsing and file-download tools, adapt this prompt and supply the course names you want:

> Find and download Mario Kart World course thumbnails from publicly accessible sources that permit me to save them for personal use. Use this exact course list: [paste course names]. Prefer PNG, or keep the original JPEG/WebP extension; do not rename another file format to PNG. Name each file after its exact course name, preserve aspect ratio, and save the files in a separate local folder. Do not guess missing course numbers or substitute courses from another game. Record each image's source link in a sources.txt file. Respect source-site terms and access restrictions. Do not alter my tracker repository, commit, publish or redistribute the images. Report any missing pictures for me to review.

Review the downloaded files and their course assignments before uploading. The tracker does not download pictures itself, and no course artwork is distributed with it.

## Discord Rich Presence

Open **Settings → Discord Rich Presence**, directly below **Make it yours**, to opt in. This shares your mode, race statistics and highlighted names with people who can see your Discord activity. It is off by default; your choice and public Application ID are saved for next launch. Discord's **desktop app** must be running and allow activity sharing; the web client is not enough.

The tracker includes its public application ID: **enable the checkbox and save**. No developer setup is needed. For an optional custom application, expand **Advanced: custom application**. To obtain your own ID, open the [Discord Developer Portal](https://discord.com/developers/applications), choose **New Application**, give it a display name such as **MKW Mogi Tracker**, then copy **Application ID** from **General Information**. Paste that ID into the tracker, enable the checkbox and save. Do not enter a bot token or client secret; neither is needed. The application name is the name Discord displays.

- **Mogi Teams:** confirmed race count, highlighted team’s net points and position, and points needed to reach the next higher-scoring team (for example, **42 pts to #1**). A sole leader shows its margin over second (for example, **12 pts ahead of #2**). Joint leaders show **Tied for #1 · 0 pts gap**; a lone team shows **No other teams**. Tied teams share a competition position.
- **Mogi FFA:** confirmed race count and current track on the first line; highlighted player's net points/position and **-x / -y** gaps to the player immediately above / leader on the second. Tied gaps are **0**; the first player shows **0 / 0**. An unidentified track shows **Current course unknown**. Lounge division is not shown.
- **Worldwides:** last-ten VR change, current/next race number and known current capture course, plus the last recorded race's gain/loss. Missing changes remain unknown.

Mogi uses the **main overlay's highlight**, not a named source's override. Pending races never add points. Long names are shortened because Discord limits status text. Discord controls the card size and provides two content rows; Teams shows a compact summary labeled Team Position rather than the team name or member-by-member scores. Updates can take about 15 seconds. “Waiting for Discord desktop” means scoring remains available while the connection retries. Disable and save to clear the activity; clearing is best-effort if Discord has disconnected.

Discord uses a fixed public square Conkdor head icon, not your locally uploaded theme icon. Your custom pictures stay local. Discord retrieves the image from its public host; it may be missing or delayed if that host or Discord’s image cache is unavailable.
