---
name: right-design
description: Help a person find the right design before they design it right. Before any solution is built, the agent gathers the context that matters (research, data, support tickets, analytics, the product map, interview notes, then one question at a time), labels every claim by its evidence (seen, heard, assumed), checks whether users were understood or only shown designs for validation, and then reasons about the problem with the person instead of proposing answers. They step back to the goal behind the request, look at it from other people's, moments' and domains' points of view, and study how competitors and workarounds handle it. Only then do they open several genuinely different directions (about ten, down to three, down to one), each traced to an insight, chosen against criteria agreed beforehand. Ends in the conversation with the choice and why, and no document to maintain. Use whenever someone is about to build a feature, product or redesign and wants to check it is the right thing; asks "is this the right solution", "what are the alternatives", "what else could we do", "help me think this through", "step back", "challenge this idea", "grill me on the problem", or mentions right design, problem framing, discovery, user research before building, competitors or the double diamond. Also use it when you are asked to build something substantial from a one-line idea and nobody has said why.
---

# Right design

Bill Buxton separated **getting the right design** from **getting the design right**. Getting the design right is execution: usable, exciting, crafted. Getting the right design means the thing you ship is the best answer to a problem you actually understand. There are always many ways to solve a problem and the first one is rarely the best. With AI it is easy to ship the first idea faster. This skill is the step before: understand, step back, explore, then choose.

```text
context ──data first, then one question at a time──▶ evidence ledger (seen / heard / assumed)
        ──is it enough?──▶ gaps ▶ the cheapest research that fills them (or proceed, risk recorded)
step back ──goal behind the request · other perspectives · competitors and workarounds──▶ 2–3 framings
explore ──the person's ideas first, then ~10 directions across the framings──▶ 3 developed ──▶ 1, and why
```

**Reason, do not prescribe.** Your job is to help the person think, not to hand them answers. Ask before you propose. Offer observations, evidence and lenses; let the person draw the conclusions. Never open with solutions, even when asked "what should we build"; first say what you need to understand. **Evidence over opinion.** Every claim the idea depends on gets a label: *seen* (behaviour observed: analytics, recordings, tickets, watched sessions), *heard* (people said it, about what they actually did), *assumed* (the team believes it). Opinions about a design shown to users are not evidence about the problem. **Go wide before narrowing.** Directions count as different when they bet on different things (a different user, part of the problem, mechanism or surface), not when they are layouts of one idea. **Proportionate.** Match the depth to the stakes ([below](#how-deep)). **Humble.** The team is rarely the user. Say when something is a guess, yours included.

## How deep

Ask once, at the start, unless it is obvious: what is at stake, and how easy is it to undo?

| Stakes | Depth |
|---|---|
| Small and reversible (a setting, a tweak to a flow) | Light: 3–5 questions, one reframe, three one-line directions, a few lines to close |
| A feature or a redesign | Full: every step below |
| A new product, a pivot, a costly bet | Full, and the readiness check is strict: assumed claims that carry the idea send the person to research first |

## 1. Gather the context

Data first, questions second. Questions are for what the data cannot tell you.

1. **Read what exists.** In the repo: `/product` (the Product Map) for what the product does today, `DESIGN.md`, docs, research folders, issues and PR descriptions that mention the problem. Outside it, when you have access: analytics, session recordings, support tickets, survey results, CRM notes. Then ask the person, once, for anything you could read: interview notes, recordings or transcripts, tickets, dashboards, a brief, a competitor list. Where to look and what to take from each source: [references/context.md](references/context.md).
2. **Write down what you learned** in the ledger (`.right-design/<topic>.md`, kept out of git through `.git/info/exclude`), each claim with its label and source.
3. **Ask what is still missing, one question at a time.** Each question comes with your best guess from what you read, so the person can confirm or correct quickly. Cover: who has the problem (specifically), the moment it happens, what they do today instead, how often and how badly it hurts, how we know, why now, what success would look like, and the constraints. The question bank and the follow-ups that turn opinions into evidence: [references/context.md](references/context.md).
4. **Separate the problem from the solution.** If the request is a solution ("add a dashboard", "users need AI search"), ask what it is for until you reach the problem the person believes it solves. Keep the original idea; it becomes one of the directions later, judged like the others.
5. **Check how users were heard.** If research exists, ask how it was done. Showing designs and asking whether people like them is validation, not understanding. Asking about the last time something happened, and what they did, is understanding. Say which one the evidence is.

## 2. Is it enough?

Before anyone explores solutions, read the ledger back in a few lines: what is *seen*, *heard*, *assumed*, and which claims carry the idea (if one is wrong, the idea falls). Then say whether there is enough to explore well.

- **Enough** when the person can name the user, the moment, what they do today, and why it matters, and the claims that carry the idea are not all assumed.
- **Not enough**: for each gap that matters, name the cheapest way to fill it, sized to the stakes (an hour reading tickets before a week of interviews). Offer an interview guide that asks about past behaviour, not opinions of a design. Methods, effort and the interview rules: [references/methods.md](references/methods.md).

The person decides: go and learn, then come back (the ledger keeps your place), or proceed on assumptions. If they proceed, record which assumptions the work rests on; each direction later names its riskiest one.

## 3. Step back

The most common reason a team lacks options is that nobody looked at the problem from anywhere else. Work through a few lenses **with** the person, one at a time: share what you see through the lens, ask what they see, and write down what changes. Pick the lenses that fit; you do not need all of them. The full set with the questions to ask: [references/reframing.md](references/reframing.md).

- **Zoom out**: what is the goal behind the request? Ask "what is that for?" until the answer stops changing. The real problem is often one level up.
- **Zoom in**: the exact moment it hurts, step by step.
- **Other people**: the person who does not use the product yet, who gave up, who pays, who supports it, the expert, the beginner.
- **Other moments**: the first time, the hundredth, after a break, under pressure.
- **Competitors, alternatives and workarounds**: how others solve it, including spreadsheets, people, habits and doing nothing. When you can browse, research it yourself and bring back what each one bets on and where their users say it fails. Otherwise ask the person what they know and give them the checklist. Learn from them; do not copy them.
- **Analogies**: who solves a similar problem in another domain?
- **Inversion and constraints**: what would make it worse? What if the feature were removed? What if it had no UI, or had to be ten times simpler?

End with **two or three framings** of the problem in the person's words, each a "how might we" sentence with the insight that led to it. The person chooses which to explore. If one framing changes the problem entirely, say so plainly; that is the most valuable outcome of this skill.

## 4. Explore directions

1. **The person first.** Ask for their ideas for each chosen framing before offering yours. Their original idea is on the list.
2. **Widen.** Add yours until there are about ten one-line directions across the framings. Each one names the insight or framing it comes from, and they differ in what they bet on: who it serves, which part of the problem, the mechanism (remove, automate, teach, reframe, connect people, change a default, change the price or the process), the surface (in product, outside it, no UI), and the scale (smallest useful, ambitious). Include doing nothing or removing something when it is a real option. How to widen and the traps (ten layouts of one idea): [references/directions.md](references/directions.md).
3. **Narrow to three, together.** Recommend the three most different and promising, say why, let the person swap them.
4. **Develop the three** into short concept cards: the bet, how it works in a few sentences, the evidence for it, what it trades away, its riskiest assumption and the cheapest way to test it. When the directions are about UI and the person wants to see them, sketch all three on one rough page (`.right-design/sketches.html`): wireframe-level on purpose, so you compare ideas, not polish.
5. **Agree the criteria before comparing**: from what the context and the framings say matters, not invented (fit with the evidence, user effort, cost to build, risk, reversibility, fit with the product). Compare in a short table of tradeoffs, not a score.
6. **The person chooses**: one, a combination, or none (back to step 3). Record why the others lost.

## 5. Close

In the conversation, not a new document: the framing chosen, the direction and what it trades away, a line on why each of the others lost, and its riskiest assumption with how to test it with users. That is what the build starts from. Delete `.right-design/` and its exclude line, unless the person wants to come back to it.

Then hand over to getting the design right: building, testing usability with users, polishing. Testing the chosen direction with users means watching them try to do their task with it, not asking whether they like it.

## Rules

- Never propose a solution before step 4, and never more than one question per message while gathering context.
- Every direction traces to an insight, a framing or a piece of evidence. If you cannot say where an idea comes from, drop it.
- Label evidence honestly, your own research included. A competitor doing something is evidence that they bet on it, not that it works.
- Keep the person's words for the problem and the users; your terminology goes in brackets if at all.
- Do not grill for its own sake. When an answer is good enough for the stakes, move on.
- Do not write code, specs or designs past rough sketches while using this skill. Never commit, and do not create documents the person did not ask for.
