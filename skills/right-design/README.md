# Right design

> Find the right design before you design it right.

Bill Buxton separated *getting the right design* from *getting the design right*. Getting the design right is execution: usable, exciting, crafted. Getting the right design means the thing you ship is the best answer to a problem you actually understand. There are always many ways to solve a problem and the first one is rarely the best. With AI, it is easy to ship the first idea faster.

This skill is the step before building. The agent does not hand you solutions. It helps you reason about the problem: it reads what you already know, asks what it cannot read, steps back with you to look at the problem from other angles and at how others solve it, and only then explores several genuinely different directions with you, down to one, and why.

## How it works

1. **Context, data first.** The agent reads what exists: your Product Map, docs, research notes, issues, support tickets, analytics when it has access. It asks you once for anything else it could read, then asks what is still missing, one question at a time, each with its best guess so you can confirm or correct. Every claim goes in a ledger labelled **seen** (behaviour observed), **heard** (people told us what they did) or **assumed**. It also asks how users were heard: talking about the last time something happened is understanding; showing a design and asking whether they like it is not.
2. **Is it enough?** It reads the ledger back and points at the claims that carry the idea. If those are only assumed, it suggests the cheapest way to learn each (an hour of reading tickets before a week of interviews) and can write an interview guide. You decide whether to go and learn or to proceed with the risk recorded.
3. **Step back.** With you, it looks at the problem through a few lenses: the goal behind the request, the exact moment, other people (who gave up, who pays, who receives), other moments, analogies, inversion, removing instead of adding. It researches competitors, alternatives and workarounds (when it can browse) and brings back what each bets on and where its users say it fails. You end with two or three framings of the problem.
4. **Explore.** Your ideas first, then its own, to about ten one-line directions that bet on different things, each traced to an insight. You narrow to three together; it writes each as a short concept card (the bet, evidence, tradeoff, riskiest assumption, cheapest test) and, if you want, sketches all three on one rough wireframe page. Criteria are agreed before comparing; you choose.
5. **Close.** In the conversation: the framing and direction chosen, why the others lost, and how to test its riskiest assumption with users. No document to maintain.

The depth follows the stakes: a reversible tweak gets a few questions and a few lines; a new product gets the full process.

## Install

Any agent that reads `SKILL.md` (Claude Code, Codex, Cursor, and others). This installs only this skill; add `-g` to install it in your user directory instead of the project:

```bash
npx skills@latest add nuthinking/skills --skill right-design
```

Claude Code as a plugin (this installs all the skills in this repo): `/plugin install nuthinking-skills --marketplace nuthinking/skills`.

Then ask: "before we build reminders, help me check it's the right thing", "what else could we do about late payments?", "step back with me on this onboarding idea", or "grill me on the problem".

## What stays in your repo

Nothing. Working notes (the evidence ledger, optional sketches) live in `.right-design/`, excluded from git, so you can pause to go and learn something and come back; they are deleted when you are done.

## Pairs with

- [`product-map`](../product-map): the map is where the agent learns what the product does today.
- [`ui-tweaks`](../ui-tweaks) and [`design-catalog`](../design-catalog): getting the design right, once the right design is chosen.
