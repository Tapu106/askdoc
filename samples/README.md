# Test PDFs

Small made-up documents for the tests. Nothing here is real or private.

## sample_clean.pdf (3 pages)

A well-made PDF, printed from a web page by Chrome with a Unicode Bengali font. Looks right and extracts right.

| Page | Content | Expected verdict | Tests |
|:---:|---|---|---|
| 1 | "Scholarship Policy", Eligibility (ন্যূনতম সিজিপিএ ৩.৫০ …), Payment (বৃত্তির পরিমাণ মাসিক ৫,০০০ টাকা। …, আবেদন ফি ৫০০ টাকা। …) | `OK` | C1, R1, R2, R4 |
| 2 | Blank | `EMPTY` | C3, R1 |
| 3 | Renewal (বৃত্তি প্রতি বছর নবায়ন করতে হবে। …), a `†` footnote and `©` | `OK` | C1: one `†` and `©` must not look like Bijoy |

## sample_problems.pdf (3 pages)

A broken PDF. Each page plants one problem in the text layer, so it also looks wrong when opened.

| Page | Problem planted | Expected verdict | Tests |
|:---:|---|---|---|
| 1 | English heading, then "আমার সোনার বাংলা …" typed in the Bijoy encoding: `Avgvi †mvbvi evsjv …` | `LEGACY_FONT` | C2 |
| 2 | Three words that start with a sign: `িক` (vowel sign), `্কর` (hasanta), `োন` (o-sign) | `CHECK`, note says 3 | C4 |
| 3 | সোনার written decomposed (ে + া instead of ো) | `OK`, text holds the composed ো | R3 |

## sample_long.pdf (2 pages)

Made for step 2 (cutting into pieces). Printed by Chrome like `sample_clean.pdf`. A made-up student handbook.

| Page | Content | Tests |
|:---:|---|---|
| 1 | Title "Student Handbook 2026", then "Hostel Rules": 7 paragraphs and a 3-item fee list, about 330 tokens, so it must split. Holds `৩.৫০`, `3.50`, `Dr.`, `e.g.`, a `?` and a `!` | C2, C4, C6, C8, R5 |
| 2 | Starts with no heading (still Hostel Rules), then a short "Library" section | C5, R3, R6 |

The list bullets do not come out as text: list items extract as indented lines.

Known flaw, kept on purpose: PyMuPDF loses some Bengali letters from this Chrome print. For example `শিক্ষার্থী` comes out as `শিক্ষাথী`, `দেওয়া` as `দেওয়াা`, `লাইব্রেরি` as `লাইেরি`. Every macOS Bengali font tried lost about 7 of 103 words. This is a step 1 (reading) issue, not tested here.

## sample_locked.pdf

`sample_clean.pdf` with a password. Expected: `ReadError` mentioning the password (C6).

## sample_no_pages.pdf

A valid PDF with zero pages, written by hand (PDF tools refuse to make one). Expected: `ReadError` (C7).

## Not stored here

Missing file, corrupt bytes and a `.txt` renamed as input (C5) are made inside the tests, since they are not real PDFs.

Found while making these: a sign at the very start of a line (for example `্কর`) gets attached by PyMuPDF to the end of the previous line. That is why the planted words on page 2 sit in the middle of a line.
