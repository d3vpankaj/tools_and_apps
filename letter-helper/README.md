# Letter Helper

Paste an official letter and see what you have to do, by when, and where the letter says so.

![Letter Helper in demo mode, showing the deadlines found in a made-up water bill with one of them highlighted in the letter](screenshot.png)

## The problem

Letters from councils, landlords, banks, schools and hospitals are often long and formally
written. The part that matters, such as "reply by the 22nd or pay a fee", can sit in the middle
of a paragraph. Letter Helper pulls those parts out into a short list, and shows you the exact
words each one came from so you can check it.

## Features

- Lists what to do, with the soonest deadline first
- Shows what happens if you do nothing, the amounts of money and who to contact
- Highlights the sentence in the letter that each item came from
- Checks every AI quote against your letter, and warns you if the words aren't there
- Doesn't guess dates that can be read two ways, such as 03/04/2027
- Saves the deadlines as a calendar file, with a reminder two days before
- In AI mode, explains the letter in everyday words, in a choice of 14 languages

## Two modes

| | Demo mode | AI mode |
| --- | --- | --- |
| Needs an API key | No | Yes, and each letter costs a little |
| How it works | Looks for common wording and copies out matching sentences | Claude reads the letter and explains it |
| Plain-words summary, other languages | No | Yes |
| Where your letter goes | Stays on your computer | Sent to Anthropic |

The screenshot shows demo mode.

## Tech

Node.js, the [Anthropic SDK](https://github.com/anthropics/anthropic-sdk-typescript) with Claude
Opus 5.6, and [Zod](https://zod.dev). The page is plain HTML, CSS and JavaScript.

## Install and run

You need Node.js 22.9 or newer.

```
git clone -b letter-helper https://github.com/d3vpankaj/tools_and_apps
cd tools_and_apps/letter-helper
npm install
npm start
```

Open http://localhost:4321. It starts in demo mode.

For AI mode, copy `.env.example` to `.env`, put your [Claude API key](https://platform.claude.com/)
in it and start the app again. Set `PORT` if 4321 is already in use.

## Example

1. Click **Water bill** to load a made-up letter, or paste your own.
2. Click **Explain this letter**.
3. Click **Show in letter** under any item to see where it came from.
4. Click **Add the dates to my calendar** and open the downloaded file in your calendar app.

Run the tests with `npm test`. They don't need a key.

## Limitations

- AI mode has only been tested against a stand-in for the Claude API, not with a real key. How
  well it explains real letters has not been measured.
- The AI can misread a letter or miss something. The quote check proves that the words are in the
  letter, not that the explanation is right. Read the letter too.
- It does not give legal, medical or financial advice.
- Demo mode only knows common English wording. It will miss unusual phrasing.
- It takes pasted text only, not photos or PDFs. Letters can be up to 30,000 characters.
- In AI mode, Anthropic may keep what you send for a time under its data policy. Take out details
  you would rather not share.
- It has been tested on Windows with Chrome only.
