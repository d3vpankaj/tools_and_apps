# Sub Spotter

Give it your bank statement and it lists the payments that keep repeating, what each one costs a year, and which ones went up in price.

![Sub Spotter in a terminal, listing subscriptions found in a made-up bank statement with their yearly cost and price rises](screenshot.png)

## The problem

Small monthly payments are easy to forget, and a price rise is easy to miss when it's one line
among hundreds. Banks let you download your statement, but reading through a year of it is slow.
Sub Spotter does that part, so you can decide what to keep and what to cancel.

## Features

- Finds weekly, fortnightly, four-weekly, monthly, quarterly, half-yearly and yearly payments
- Shows the yearly cost of each one, and a total
- Points out the latest price change and when it happened
- Keeps bills that vary, such as electricity, in their own list
- Lists payments that seem to have stopped
- Tells apart two plans from the same company
- Reads CSV files from many banks: different column names, date styles, and number formats
- Takes several files at once and counts overlapping payments once
- Works offline. Your statement is never sent anywhere

## Tech

Python, standard library only. There is nothing else to install.

## Install and run

You need Python 3.10 or newer.

```
git clone -b sub-spotter https://github.com/d3vpankaj/tools_and_apps
cd tools_and_apps/sub-spotter
python sub_spotter.py sample_statement.csv
```

The sample statement is made up. To use your own, download a CSV from your bank's website. Six
months or more works well, and yearly payments need a bit over a year.

## Examples

```
python sub_spotter.py jan-jun.csv jul-dec.csv --currency £
python sub_spotter.py statement.csv --ignore rent --ignore mortgage
python sub_spotter.py statement.csv --save repeats.csv
```

If your bank's file isn't read correctly, you can say how it is laid out:

| Option | What it does |
| --- | --- |
| `--day-first` or `--month-first` | Says how to read dates like 03/04/2027 |
| `--spending positive` or `negative` | Says how money going out is shown |
| `--date-col`, `--description-col`, `--amount-col`, `--debit-col`, `--credit-col` | Picks a column by heading or number |

## How it decides

It groups payments with the same name, ignoring reference numbers, then checks the days between
them. Most patterns need three to five payments. Yearly ones need two, and are marked as a guess.

## Limitations

- CSV only. It doesn't read PDF or Excel statements
- It can't find a subscription you have paid only once
- If the name on your statement changes, the payments may not be matched up
- Two subscriptions from one company at the same price can be missed
- Anything regular can show up, including rent or a monthly haircut. Use `--ignore` for those
- It doesn't convert currencies, and it can't cancel anything for you
- It has been tested with made-up files in common bank layouts, not with every bank's real export

## Tests

```
python -m unittest discover tests
```

`make_sample.py` recreates the sample statement.
