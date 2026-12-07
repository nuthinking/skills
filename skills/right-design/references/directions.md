# Exploring directions

Go from about ten directions to three to one. The person's ideas come first; yours fill the gaps. Every direction comes from somewhere: a framing, an insight, a competitor's gap, an analogy, a piece of evidence.

## Widen

Ask the person for their ideas for each framing. Then add yours, varying what the direction bets on:

| Vary | Examples |
|---|---|
| Who it serves | The freelancer, the client who pays, the accountant |
| Which part of the problem | Before the invoice is sent, at the due date, after it is late |
| The mechanism | Remove the step, automate it, teach, change a default, make it social or visible, change the price or the terms, change the process outside the product |
| The surface | In the product, in email or chat, in another tool they already use, no UI at all |
| The scale | The smallest useful thing this week, the ambitious version |
| Doing less | Doing nothing, removing something, fixing what exists |

Write each as one line with its origin:

```text
1. Automatic polite reminders before and after the due date        (original idea)
2. Clients pay by card from the invoice in one tap                 (framing 2: client friction)
3. A "likely late" flag from each client's payment history         (framing 3: decide what to chase)
4. Late fee terms added to invoices by default                     (analogy: library fines)
5. A weekly "who owes you" digest instead of per-invoice alerts    (zoom out: cash flow view)
6. Partial upfront deposits on new projects                        (other moments: before the work)
7. Factoring: get paid now, we chase                               (competitor gap: nobody offers it to solo freelancers)
8. Fix the invoice email that lands in spam                        (seen: 12% bounce or spam in analytics)
9. Do nothing; most pay within 10 days                             (seen: median 6 days late)
10. Shared calendar entry for the client's accounts team            (workaround: freelancers already do this by hand)
```

## Traps

- **Ten layouts of one idea.** "Reminder in a modal / in a banner / in email" is one direction. If two lines would be judged by the same evidence and fail for the same reason, merge them.
- **Only what the product already does.** At least one direction should live outside the current UI or change a process.
- **Only features.** Removing, fixing, defaults and doing nothing are directions too.
- **Your favourite.** Present yours with the same weight as the person's, and do not argue for one before the criteria exist.
- **Copying a competitor.** A competitor's choice is an input, not an answer; say what their users complain about.

## Narrow to three

Recommend the three that are most different from each other and best supported by the evidence, and say why in a line each. The person swaps or keeps them.

## Concept cards

```text
B. One-tap card payment from the invoice
The bet       Clients pay late because paying is a chore, not because they cannot.
How it works  The invoice email has a Pay button; the client pays by card or bank transfer
              in one step; the freelancer sees it paid instantly.
Evidence      heard: 3 of 6 freelancers said clients "forget" until they nag;
              seen: invoices where freelancers pasted their own payment link were paid
              4 days sooner (analytics, 140 invoices).
Trades away   Card fees (who pays them?); not for clients who must pay through procurement.
Riskiest      Clients' accounts teams will pay from a link rather than their own bank run.
Test cheaply  Add a payment link by hand to 20 real invoices; compare days to pay.
```

## Sketches

When the directions are about UI and the person wants to see them, put all three on one page (`.right-design/sketches.html`): grey boxes, real words, no colour or polish, the same level of finish for each. The point is to compare ideas side by side; polish makes people judge craft instead.

## Converge

1. **Criteria first**, from what the context and framings say matters, agreed before anyone compares: fit with the evidence, how much it asks of the user, cost to build and run, risk (how many assumed claims it rests on), how easy it is to undo, fit with where the product is going. Three or four, in the person's words.
2. **A tradeoff table**, a few words per cell, no scores. Scores make guesses look precise.
3. **The person chooses**: one, a combination (say what each part brings), or none (go back to stepping back; that is a valid result). Record a line on why each of the others lost; it saves the next team from re-litigating it.
