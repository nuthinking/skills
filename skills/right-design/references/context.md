# Gathering the context

The goal is to understand the problem well enough to explore it, with every claim labelled by how we know it. Read before you ask. Ask only what reading could not tell you, one question at a time, each with your best guess.

## Where to look

| Source | Where | What to take from it |
|---|---|---|
| Product Map | `/product` (`features.md`, `flows/`) | What the product does today around the problem; the flow where it happens; features that already half-solve it |
| Design docs | `DESIGN.md`, `docs/`, ADRs, RFCs, PRDs | Decisions already taken and why; constraints |
| Research | `research/`, `docs/research/`, Notion or Drive exports, interview notes, transcripts | Who was talked to, when, how (see "How users were heard"), what they described doing |
| Issues and PRs | the tracker, PR descriptions, `TODO`s and comments in the code | How often the problem is raised, by whom, in whose words; earlier attempts and why they stopped |
| Support | ticket exports, help-centre searches, community forums, app-store reviews | Frequency, severity, the words users use, workarounds they describe |
| Analytics | event dashboards, funnels, retention, feature usage (an analytics tool when you have access) | Where people drop off, how many reach the moment, whether a feature is used at all |
| Recordings | session replays | What people actually do at the moment; hesitation, repeated attempts, abandoning |
| The code | the routes and components of the flow | What the experience really is today, including edge cases nobody mentions |
| The person | what they know, what they have, who else knows | Everything above that is not written down |

Ask the person once for things you could read: "Do you have anything I can look at: interview notes, recordings, tickets, a dashboard, a brief, a list of competitors? Paste, attach or point me to it." Accept anything; a rough note is better than a memory.

## The ledger

Keep it in `.right-design/<topic>.md`. One line per claim:

```text
| Claim | Label | Source |
| Freelancers chase late invoices by email, one by one | heard | 4 of 6 interviews, Oct 2026 (research/invoicing.md) |
| 38% of invoices are paid after the due date | seen | analytics, last 90 days |
| Reminders would fix it | assumed | the team |
| Freelancers would pay for automatic reminders | assumed | founder's guess |
```

- **seen**: behaviour observed: numbers from analytics, recordings, tickets, someone watched doing the task.
- **heard**: people told us, about what they did (past behaviour, specific events). Count how many said it.
- **assumed**: what the team, the person or you believe. Not bad, just not known.

Add the date when it matters: a two-year-old interview about a market that changed is weak. Mark the claims that **carry the idea**: if one is wrong, the idea falls.

## The questions

One per message, with your guess from what you read ("From the tickets it looks like this is mostly agencies with more than 20 clients; is that right?"). Skip what the reading already answered. Roughly in this order:

1. **Who**: who exactly has this problem? A role, a situation, a size; not "users". Who does not have it?
2. **The moment**: when does it happen? What were they trying to do just before?
3. **Today**: what do they do about it now? (Workarounds, other tools, a person, putting up with it.) If they do nothing, why not, and is it a problem then?
4. **How much**: how often, and how bad when it happens? Time, money, risk, embarrassment, giving up.
5. **How we know**: for each answer above, where it comes from. This is where labels come from.
6. **Why now**: what changed, or why has it not been solved already?
7. **Success**: what would be different for them if this were solved? How would we see it?
8. **Constraints**: time, team, technology, regulation, things that must not change.
9. **The idea**: if the person came with a solution, what problem it is for (keep asking "what is that for?").

## Turning opinions into evidence

| They say | Ask |
|---|---|
| "Users want X" | "Who asked, and what were they trying to do when they asked?" |
| "Everyone has this problem" | "Tell me about the last person who had it. What did they do?" |
| "It would save them time" | "How do they do it today, and how long does that take?" |
| "Users loved the prototype" | "What did they do with it? What did they try to do that it could not?" |
| "Competitors have it" | "Do their users use it? What do their users complain about?" |
| "We are the users" | "How are you different from the people we sell to?" |

## How users were heard

If research exists, ask how it was done, and say what kind of evidence it is.

- **Understanding** (strong): open conversations about the last time the problem happened; watching people do the task; diary studies; support conversations. People describe what they did.
- **Validation** (weak about the problem): showing a design and asking if they like it, would use it, or would pay. People are polite, and they answer about the design, not their problem. Useful later, for usability, not to define the problem.
- **Second-hand** (medium): sales or support summarising what customers said. Ask for the raw words when possible.

## Problem or solution?

Requests often arrive as solutions: "add a dashboard", "we need AI search", "let users export to CSV". Each hides a problem ("managers cannot see who is behind", "people cannot find old documents", "accountants need the numbers in their own tool"). Ask what it is for until the answer stops changing; that is the problem to frame. Keep the original request; it becomes a direction in step 4, judged against the others, not dismissed.
