# The check of the official sources

The fees, bulletins and explanation codes in Fee Desk must be the ones that are in force. `scripts/data-pipeline.py` reads every official source again, rebuilds what changed, compares it with a second, independent reading, and writes a notice of what was added, removed or changed.

## When it runs

- **On GitHub, on its own** (`.github/workflows/friday-data-update.yml`): every Friday, on the 15th of every month, and on the day a new edition takes effect that was published early. GitHub starts scheduled work hours late or not at all, so the workflow looks twice a day whether a check is due and not yet done (`scripts/check_log.py`; the log is `log.json` on the branch `check-log`). A check that could not read every source is repeated, six times in three days at most, and is then reported in an issue.
- **On the 15th of every month, by Claude** (owner's standing rule, 25 December 2026; first time on 15 January 2027): the same check, plus what a program cannot do. Claude reads the new bulletins, looks at Yukon's page, looks for bulletins of the Northwest Territories, Yukon and Nunavut, resolves what was held back, and then brings the update to the web version and both stores and tells the owner, also when nothing changed.

By hand:

```
sudo apt-get install poppler-utils; pip install pymupdf==2.3
python3 scripts/data-pipeline.py run --yukon 2026-07-07      # the day after "Last updated" on yukon.ca/payment-schedule
```

It takes about 40 seconds and leaves three files that are not committed: `notice.md` (the notice), `changes.csv` (every line that changed, before and after) and `result.json` (everything, also what was held back). A source that is silent is asked once more after a pause, so a bad day takes some minutes. Exit code 0: every source was read and nothing is open. 3: something needs a look; what is right has been kept.

## What it says about each region

Every region stands on its own, and its fee list and its bulletins too:

| State | Meaning |
|---|---|
| unchanged | the official document is the one the app was built from, or a new copy that says the same |
| changed | rebuilt, and everything agreed with the second reading. When only page numbers, headings or links moved, the notice says so |
| held | something changed, but a check found a difference; the app keeps what it has |
| unread | the source could not be read; the app keeps what it has, the next start tries again |
| waiting | a new edition is published but takes effect later; it goes in on that day |
| by hand | Yukon, when nobody gave the date on its page |

No code is added, removed or given another amount on the word of one reader. The second reading (`scripts/provinces/second_look.py`, `scripts/alberta_second_look.py`, `scripts/provinces/nl_newsletters.py check`) shares no code with the readers that build the lists. Alberta's other lists bring a second reading of their own, `scripts/alberta_<name>_look.py` (`icd9` for the diagnoses). The check runs every script with such a name: it prints one line for each difference, beginning with the code, and ends with exit code 1; when both readings agree it prints nothing. Fee codes that come from such a list have its name in `list` in `codes.json`.

A bulletin that disappears from an official list stays in the app until its own address is dead too. The check also opens every older bulletin that the app only links to. When an address no longer opens (404, or a damaged file), the notice says so once and the app shows the title without the link, until it opens again.

## After a change

1. Read the notice and the new bulletins. A bulletin can announce a code or a fee that the schedule does not print yet: the notice names such codes ("names codes that the fee list does not have"). It also names codes that are gone although no bulletin since the last edition mentions them (Saskatchewan's edition of October 2026 dropped 811D that way), and bulletins that were issued again at their old address: open those and read what is different.
2. Pull request, tests, merge. Pushing to `main` builds the public site on the branch `gh-pages`.
3. Web version: publish that build to feedesk.medibrisa.com (branch `live`) and look at one changed fee there.
4. iPhone and Android: app versions from January 2027 on fetch the new lists from the website by themselves (owner's decision, 25 December 2026), so step 3 reaches them too. Look at https://feedesk.medibrisa.com/web/data/lists.json: "made" must be the new edition. Copy `site/` into the app project all the same, because a new installation starts with the lists inside. Until those versions are in both stores, new fees reach phones only with a store version: copy, build, submit ([scripts/stores/README.md](../scripts/stores/README.md)).
5. Tell the owner what was added, removed or changed in each region, what is live where, and what is still in review at a store.

Steps 3 and 4 can be done without the owner's Mac. The commands, and what still needs the owner, are in the project's own notes, not in this public repository.

## When something is held back

`result.json` lists every finding under `held`. For each one, open the official document at the page named and compare.

- **Our reader is wrong** (a new column, a moved heading, a code printed in a new way): repair the reader in `scripts/`, add a small printed sample to its tests, run again.
- **The second reading is wrong** (the amount is printed, but far from its code): write the code into `scripts/reviewed.json` for this region and edition, with the page and the reason. It counts for that edition only.
- **The document itself is unclear or contradicts a bulletin**: leave the app as it is, and tell the owner and the publisher's answer line. Never choose a value.

To run again, put the data back first. Otherwise the new notice leaves out what the first run has already written:

```
git checkout -- site data-sources.lock.json data-printed.json scripts/provinces/editions.json
python3 scripts/data-pipeline.py run --offline      # the documents of the first run; with the same --yukon
```

Never edit `site/data` by hand and never lower a check to get an update through. "The automatic tests failed on the new data" is handled the same way: find out which of the two is wrong.

## When a reader asks

Some things only a person can decide: which codes a new remark belongs to, or whether a code needs the heading above it in its name. The reader of that region then prints a line that begins with the region's letters (`AB: …`, `NL: …`). The notice repeats these lines after "To read in the document before this goes out", and `result.json` lists all of them under `questions`. The amounts beside them are confirmed already. Open the page, correct the table that the line is about, and run again before the update is merged.

## What to know about each region

- **Alberta**: price list, procedure list, rules, modifiers, explanatory codes and diagnostic codes of one edition are rebuilt together. Its server answers "Internal Server Error" in bursts; the run keeps asking for some minutes. It asks about small headings in the procedure list that nobody has read yet, and about new codes below one: "With removal of tumor" says nothing without "Cervical laminectomy" above it. `HEADED` in `scripts/update-data.py` names the codes that need their heading, `ENOUGH` the headings that no code needs. From one edition to the next the margins and the height of a page change (April 2026 against November 2026: a space more on the left, a line lower, the label "Classification: Public" beside the last line of a table); both readings find a table by its first line, not by a fixed place.
- **Manitoba**: the Physician's Manual and the explanation codes stay at one address, so a new document is noticed by its SHA-256 (`data-sources.lock.json`). The build stops when a tariff of the manual's index is not read. The headings come from the size and weight of the type; where the type misleads, or a heading ends before the next one, the table of `scripts/provinces/mb_heads.py` says what stands above the tariffs. The reader asks when a line of that table finds nothing any more, or when a tariff is not printed where the list has it (`MB: mb_heads.py: …`): look at the page and correct or delete the line. After a new edition also run `python3 scripts/provinces/heads.py MB`. It lists the headings that are new or gone, with their pages and tariffs: look at those pages. What the manual prints below a tariff or above a group stands with every tariff it is about (`scripts/provinces/mb_notes.py`). A text that begins at the margin says nothing about which tariffs it means, so somebody has to read it: the reader asks about each one that its table does not have, and about each line of the table that finds nothing any more (`MB: mb_notes.py: …`). Look at the page and add, correct or delete the line; `-` stands for a text that is not shown (rules of a whole section, examples, references). Then run `python3 scripts/provinces/notes.py MB`, which reads the manual once more with another program and says which note is not printed like that, and which "Note" of the manual is missing. No amount depends on any of this.
- **Saskatchewan**: a new edition is a new file. The explanation codes are a chapter of the Payment Schedule and change with it. The heading of a code comes from the order of the page; where a heading ends before the next one, and which one holds others, is written in the table of `scripts/provinces/sk_heads.py`. When a line of that table finds its heading no longer, the reader asks (`SK: sk_heads.py: no heading "…"`): look at the page and correct or delete the line. After a new edition also run `python3 scripts/provinces/heads.py SK`. It lists the headings that are new or gone, with their pages and codes: look at those pages. A heading that is not printed in bold looks like a remark (126P, the laparoscopic hysterectomy, stood under "Hysterectomy – open" until December 2026): read the lines between two groups. The remarks right below a code belong to it; a text above a group, between two groups or at the foot of a table is about several codes, and nothing on the page says which. The table of `scripts/provinces/sk_notes.py` says so, line by line: how the text begins, then its codes (`below` for all codes under its heading, `own` for the code above it, `section`, `rest`, or numbers), `-` for a text that is not shown. The reader asks about each text that the table does not have and about each line of the table that finds nothing any more (`SK: sk_notes.py: …`): look at the page and add, correct or delete the line. What holds for many codes and stands with none of them (supplements, premiums, the classes of bones) is linked in the "rules" tab; `SK_GENERAL` in `build_prov.py` has its titles. Then run `python3 scripts/provinces/notes.py SK`, which reads the schedule once more with another program. It says which text of the app is not printed like that, and which printed line is neither in the app nor in `scripts/provinces/sk_left_out.txt`, the lines left out on purpose. Read each line that it prints on its page and bring it into the app. Only when all the others are rightly left out, `python3 scripts/provinces/notes.py --keep` writes that file again. No amount depends on any of this.
- **Newfoundland and Labrador**: the build stops when the date of the schedule changes, until the codes that were announced in newsletters (`scripts/provinces/nl_newsletters.json`) have been compared with the new schedule: codes that the schedule prints now come out of that list, and the percentages are checked again. Then set `schedule` in that file to the new date. The on-call codes come from the On-Call Payment Program Manual: the check says when the ministry's page lists a newer one, and then its rates are copied into the same file. The names, headings and conditions of its codes are read from the place of the words on the page (`scripts/provinces/nl_names.py`, from pull request 39 on), and `row_names.py` makes the short name for the list of results. It asks about a remark it has not seen before (which stays with the codes beside it until somebody has read the page and written its codes into `nl_remarks.json`), a service printed without a code of its own (“Clavicle - no reduction … VF”: the codes beside it say what it is paid with), a bold heading that no code would show, a remark that is no longer printed, a line of the table `READ` that is printed differently now, a code that is printed but not in the list, and codes that would share a short name. The page doesn't show where some bold headings end (`STOPS`: 94480, a repair of the larynx, stands below “Excision”) or that one stands above others (`OVER`): these places were read by a person, are known by their codes, and the build asks when a code of these tables or its heading has changed. Correct the tables before the update goes out. No amount depends on them. A code without a name stops the build. So does a code that the table reader found with its amount and `nl_names.py` did not find on the same page (`nl_names.py: no place for …`): open that page, see how the line is printed (another column, another size of type, a code in two pieces), and repair `read()` in `nl_names.py`. The amounts are not the problem.
- **Northwest Territories**: one tariff at one address. Eleven codes stand only in its Preamble; the build stops with a message when the words about them change, and then somebody must read the new edition. A line without a code that is no heading (the sentence above AN-008 to AN-024) is about the codes below it: `build_nt()` in `build_prov.py` knows the one of today and prints “NT: page …” for any other; read it on the page and add it there. No bulletins found so far; look at https://www.hss.gov.nt.ca and https://gnwt.ca/resources/insured-services-tariff.
- **Yukon**: yukon.ca refuses automatic programs. Read https://yukon.ca/payment-schedule in a browser. If "Last updated" is later than `pageUpdated` in `scripts/provinces/editions.json`, compare the schedule there with the app (`scripts/provinces/yt.py`), then write the new day into that file. The same date says only that the page has not changed, not that the fees were compared: the notice says so, and "Last checked by the app" under Yukon's fees stays the day on which the schedule itself was read (`checked` in `site/data/prov/YT.json`). With a new schedule, change the month in `NONE` in `scripts/provinces/bulletins.py` too.
- **Nunavut**: fees are a Schedule to the Medical Care Regulations, so a change comes as a new regulation. The check reads the lists of this year's and last year's regulations and says when one is about medical care. If it does not touch the Schedule, write its number into `scripts/reviewed.json` under `NU`, `regulations`, with the reason. The app has no fee schedule for Nunavut yet and says so.
- **Bulletins of the Northwest Territories**: none so far (2 January 2027). Should one come out, it is in the government's list of publications, https://gnwt.ca/resources. The check asks that list for five words ("insured services", "tariff", "fee schedule", "billing", "physician") and names every document since April 2025 that nobody has read yet. Read it. If it is not about fee codes, write its name into `NWT_READ` in `scripts/data-pipeline.py`; if it is, the region gets a list of bulletins (`scripts/provinces/bulletins.py`).

Regions that are not in the app (British Columbia, Ontario, Quebec, Prince Edward Island, New Brunswick, Nova Scotia) are not part of the check, and nothing of them may be published.

## Tests that quote a document

Some tests in `tests/pipeline` compare amounts that were copied by hand from one edition (`tests/pipeline/quoted.py`). They are left out as soon as the app has a newer document, because the second reading has confirmed that one. When you work on a reader, copy new examples. `tests/pipeline/test_another_edition.py` plays the day of a new edition in every region and runs all the other tests on it: a test that would hold up the update, because it quotes today's amounts without saying so, fails there first.
