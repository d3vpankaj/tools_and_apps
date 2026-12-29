# Dinner Sync

Tells you when to start each dish so the whole meal is ready at the same time.

![Dinner Sync planning a roast dinner](screenshot.png)

## The problem

Cooking one dish is easy. Cooking four and having them all hot at 7 o'clock means doing
sums backwards in your head, and it is easy to find the potatoes need another half hour
when everything else is on the table.

Type in your dishes and the time you want to eat. Dinner Sync works backwards and gives
you one list of what to do and when.

## Features

- Works backwards from your eating time, through resting, cooking and prep
- Never plans two lots of prep at once, since you only have one pair of hands
- Warns you when two dishes share the oven at temperatures more than 10 °C apart
- Timeline of the whole meal, with a line showing the current time
- Step list you can tick off, with the next step and time left at the top
- If you are already too late to start, offers a time you can still make
- Remembers your meal in the browser. There is no account and nothing is uploaded

## Tech

React 19 and Vite, plain CSS, and Vitest for the scheduling tests. No other libraries.

## Install and run

You need Node.js 22 or newer.

```
git clone -b dinner-sync https://github.com/d3vpankaj/tools_and_apps
cd tools_and_apps/dinner-sync
npm install
npm run dev
```

Open the address it prints, usually http://localhost:5173.

Run the tests with `npm test`, or make a production build with `npm run build`.

## Example

Click **Load a sample meal** and set the time to 19:00. You get:

| Time | Step |
| --- | --- |
| 5:10 PM | Prep Roast chicken |
| 5:25 PM | Roast chicken in the oven at 200 °C |
| 5:35 PM | Prep Apple crumble |
| 5:55 PM | Prep Roast potatoes |
| 6:10 PM | Apple crumble and Roast potatoes in the oven |
| 6:45 PM | Take Roast chicken out of the oven to rest |
| 6:47 PM | Prep Green beans |
| 6:50 PM | Take Apple crumble out of the oven to rest |
| 6:52 PM | Green beans on the hob |
| 7:00 PM | Eat |

It also points out that the crumble wants 180 °C while the other two want 200 °C.

## Limitations

- It uses the times you type in. It does not know recipes or how long food takes to cook,
  so check that meat is cooked through as you normally would.
- No alarms or notifications. Keep the page open and look at it, or set your own timers.
- It does not add time for heating the oven or boiling water. Add that to the cooking or
  prep time.
- It warns about oven clashes but does not rearrange the meal to fix them, and it does not
  check whether everything physically fits in the oven.
- Only prep counts as hands-on. Stirring or turning food while something else is being
  prepped is not planned for.
- Celsius only, one meal at a time, saved in one browser.
