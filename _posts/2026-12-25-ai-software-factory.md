---
title: "I Tried Building a Small AI Software Factory"
excerpt: "Two SQL queries gave me $124 and $25 for the same four rows. I could get either one to pass all 341 tests. So what work can I hand over to an agent?"
date: 2026-12-25 00:00:00 -0800
categories:
  - Software-Development
tags:
  - ai
  - software-factory
  - agents
  - python
  - sqlite
header:
  teaser: /assets/images/post/2026-12-25-factory-credit.svg
---

I got **$124** from the first query and **$25** from the second one. Same SQLite database. Four rows.

I was quite happy with the second query. It passed all 341 cases I tried. Then I changed one business rule in my test code and ran both queries again. The first one passed all 341.

I got curious about software factories after reading how the Grok team built their Android app. [Two engineers, seven Grok Build Projects and 6,806 pull requests merged in a month](https://grok.com/news/how-we-built-grok-android). At that volume, who reads the code? And if one agent reviews another agent's work, what happens when they both misunderstand the ticket?

I wanted to try the smallest version of an **AI software factory** I could think of. So I brought back `credit-73` from [my Temporal experiment](/software-development/trying-temporal/).

![Four deliveries for two credit requests. Counting the first delivery for each gives $124. Holding the disputed request leaves $25.](/assets/images/post/2026-12-25-factory-credit.svg){: .align-center}

You can [run the demo](#run-it-yourself), [skip to the company examples](#how-far-have-companies-taken-this) or jump to [what I think happens to engineering jobs](#will-ai-software-factories-replace-software-engineers).

## What makes this a factory?

If I ask an AI to write a query, paste it into SQLite, notice the wrong total and go back to the chat, I'm running the whole process myself.

With a software factory, I can put a ticket in a queue and leave. Software picks up the ticket, gives an agent a place to work, runs checks on the change and decides whether to try again, ask for help or send the result for review. Some teams let it merge and deploy within limits they set.

The part I wanted to try was the decision to accept the work. I installed Codex CLI and wrote a [small Python script](/assets/code/factory-demo/factory.py). I gave Codex one job, writing a SQLite query. Python owned the examples, the extra checks and the decision to stop. There's no queue or deployment in my version.

![Python sends the ticket to Codex, runs the query in SQLite and compares the results. It can supply one extra rule and retry once before stopping.](/assets/images/post/2026-12-25-factory-loop.svg){: .align-center}

## One request, two amounts

Last time I was trying to avoid issuing the same credit twice. This time I'm writing a report over the incoming requests, before deciding what to post to the customer's account. One store, one customer. Each delivery gets a new sequence number.

Here's the interesting part of my ticket.

> Sum the credits in cents. Retries happen, so count each request_id once. Return one row with one integer.

I gave it three examples.

| Deliveries | Expected total |
| --- | ---: |
| Nothing yet | $0 |
| A for $25, then A for $25 again | $25 |
| A for $25, B for $25 | $50 |

That last one catches a tempting shortcut. `SUM(DISTINCT cents)` would give me $25. Two people on the support team can each issue a $25 credit and both requests should count.

The [first query](/assets/code/factory-demo/attempt-1.sql) passed all three. It picked the earliest delivery for each request ID using `MIN(seq)`. So far so good.

I had kept two cases out of the prompt. In one, `credit-73` arrived for $25 and then $99. In the other, I changed the order and mixed in a perfectly good credit.

| Sequence | Request | Amount |
| ---: | --- | ---: |
| 1 | credit-73 | $99 |
| 2 | credit-74 | $25 |
| 3 | credit-73 | $25 |
| 4 | credit-73 | $99 |

I opened that second case in [Datasette](https://docs.datasette.io/en/stable/sql_queries.html) and ran the query. The first two rows counted. I got `12400` cents.

[![My first query in Datasette selects the earliest delivery per request. SQLite returns 12400.](/assets/images/post/2026-12-25-factory-first.png)](/assets/images/post/2026-12-25-factory-first.png)

That seems reasonable if the first amount was already approved. For this report I wanted to leave disputed requests out until somebody checked them. **I deliberately left that detail out of the first ticket.** There was no way to tell which behavior I wanted from those three examples.

Before the run, I'd written the extra rule in Python. When the checks failed, the script started a fresh Codex process with the original ticket and this addition.

> If the same request_id has more than one distinct amount, exclude that entire ID from this report until someone reviews it. Still include all other valid IDs.

The [second query](/assets/code/factory-demo/attempt-2.sql) grouped the rows by request ID. I like the little `HAVING` clause here.

```sql
GROUP BY request_id
HAVING MIN(cents) = MAX(cents)
```

The amount is `NOT NULL`. If the smallest and largest amounts agree, every delivery in that group agrees. Otherwise the whole group drops out. Only `credit-74` survived.

[![My second query in Datasette groups by request ID and keeps groups with equal minimum and maximum amounts. SQLite returns 2500.](/assets/images/post/2026-12-25-factory-second.png)](/assets/images/post/2026-12-25-factory-second.png)

The two calls took 7.1 and 5.6 seconds on [my run](/assets/code/factory-demo/live.txt). I didn't send the first query or the failing rows to the second call. I supplied the missing decision ahead of time. If I didn't know what to do with a disputed credit, that's where I'd want the ticket to come back to me.

## How I got both queries to pass

With two IDs and two amounts there are four possible deliveries. I generated every sequence from zero through four deliveries, including repeats. That's `1 + 4 + 16 + 64 + 256 = 341`.

For each sequence I used a few lines of Python to calculate the expected amount independently of the SQL. Then I ran [the comparison](/assets/code/factory-demo/compare.py) with a second definition of the correct answer.

| Saved query | First delivery wins | Hold disputed IDs |
| --- | ---: | ---: |
| Query 1 | **341/341** | 105/341 |
| Query 2 | 105/341 | **341/341** |

The 105 cases are the ones where the rules agree. Those 236 disagreements say very little about how often a real store would see a conflict. I made conflicts unusually easy to generate by reusing the same two IDs.

Here's one thing **both** queries miss. Suppose there's no credit at all. The second query returns zero. Suppose there's a disputed $99 credit and nothing else. It also returns zero. How would support know there's anything to review?

My ticket asked for one integer. I'd change the report to return the disputed IDs separately before letting anyone use it. I can write another thousand checks against that integer and still miss the problem.

## Run it yourself

Download [the Python demo, both queries and my saved output](/assets/code/factory-demo.zip). Unzip it and open a terminal in `factory-demo`. The offline version uses the Python standard library. I used Python 3.9.6 and SQLite 3.54.0 on macOS.

```bash
python3 factory.py
python3 compare.py
```

You'll see two failures on the first attempt. Here's the output of those commands in an xterm.js terminal.

[![Offline replay showing both failed cases, both corrected totals and the scores reversed after switching the business rule.](/assets/images/post/2026-12-25-factory-replay.png)](/assets/images/post/2026-12-25-factory-replay.png)

To get fresh queries, I used Node.js, npm and a signed-in [Codex CLI](https://developers.openai.com/codex/noninteractive/). This part uses your account and sends the sample ticket to the model.

```bash
npm install --prefix ./tools --ignore-scripts @openai/codex@0.163.0
./tools/node_modules/.bin/codex login
python3 factory.py --live ./tools/node_modules/.bin/codex
```

I used the CLI's default model. You may get a different query, or just one attempt if it passes immediately. The CLI runs in read-only mode. Python runs the returned SQL against disposable in-memory databases with restrictions on SQL operations and a limit on work. Keep this in a throwaway environment with sample data. I wouldn't connect it to a real store.

## What if the results are correct and the report is slow?

I tried one more thing. I gave each request two identical deliveries so both queries would return the same total. Then I ran `python3 work.py` with and without an index on `request_id`.

| Deliveries | Index | Query 1 | Query 2 |
| ---: | :--- | ---: | ---: |
| 1,000 | No | 2,019,000 | 27,000 |
| 2,000 | No | 8,038,000 | 54,000 |
| 4,000 | No | 32,076,000 | 108,000 |
| 4,000 | Yes | 88,000 | 84,000 |

These are approximate **SQLite virtual machine instructions**. I used SQLite's [progress callback](https://sqlite.org/c3ref/progress_handler.html) every 1,000 instructions. [The full output](/assets/code/factory-demo/work.txt) excludes the cost of building the index. You can't turn those numbers into milliseconds.

Without the index, doubling the rows roughly quadrupled the work for the first query. [EXPLAIN QUERY PLAN](https://sqlite.org/eqp.html) showed a correlated subquery. For each delivery SQLite had to look up the first row with the same ID. Once I added the index it could go straight to that ID.

If my store actually wanted the first delivery to win, I'd keep that rule and fix the lookup. Switching to the cheaper query would quietly change how much money showed up in the report.

## How far have companies taken this?

I started reading about [Grok Build](https://grok.com/product/build) because of xAI's push into coding agents. The team has a [guide to changing the development process](https://grok.com/news/reinvent-the-sdlc-around-superintelligence), but the detail I liked most was in their [Android write-up](https://grok.com/news/how-we-built-grok-android). **They deleted a module and asked the agent to build it again.**

Before deleting it, the engineers had turned their review comments into checks. Could a fresh agent get it right without the original reviewer? Once that worked they tried three modules at a time.

For example, if one feature depends on another feature's private implementation, Bazel can reject the dependency at build time. A reviewer can go on vacation. The build rule still runs.

The Android team already had an iOS app to compare against. Agents could look up what an existing screen did, run the Android app with a test account and attach evidence. A separate reviewer agent checked the final commit. Lower-risk changes could ship automatically. The engineers handled product choices and higher-risk work.

One optimization slipped through. The iOS app preloads chats so they open faster. Agents copied that behavior to Android, where the app already had the data locally. Startup got **slower**. The team narrowed the requirement to what a user should experience and started measuring performance on the target platform. That's a much more useful detail to me than the PR count.

If you have [Grok Build Projects](https://docs.grok.com/build/agents-window/agent/projects), the entry point is **Agents Window → Projects → New Project**. Pick a repo and a model, then give the coordinator a small assignment. Projects run in the cloud. I'd start with a sample repo and ask it to reproduce one difference between two versions of a screen, attach screenshots of both and stop before editing. My own run above used Codex locally.

**[Spotify](https://engineering.atspotify.com/2025/11/spotifys-background-coding-agent-part-1)** already had software to pick repos, open PRs and get reviews. They swapped out one step. Their agent, Honk, could make edits that were awkward to script, like converting Java value types to records. By November 2025 they reported over 1,500 merged AI-generated PRs.

**[Stripe](https://stripe.dev/blog/minions-stripes-one-shot-end-to-end-coding-agents-part-2)** reported over 1,300 agent-produced PRs merging per week in February 2026, all reviewed by people. Their Minions run in isolated development environments. Ordinary code runs the linters. If CI fails and an automatic fix isn't available, the agent gets one more shot. My script has a similar limit.

**[StrongDM's AI team](https://factory.strongdm.ai/)** went as far as removing human code review. They keep some end-to-end scenarios outside the repo and built simulations of services like Slack and Jira. I'd love to be able to make Slack fail halfway through a workflow as often as I like. I'd also want to know when my fake Slack stopped behaving like the real one.

Those are the teams' own reports. I wouldn't compare a week at Stripe with a month on one Android app. The useful difference is who gets to say a change is done.

## Where I'd try it on a real project

For my seven lines of SQL I'd write the query myself. I wrote a lot more Python to check the query than I saved by generating it.

Now suppose I maintain 40 services and need to replace `getCredit(id)` with `getCredit(storeId, id)`. In half of them, the authenticated store is already available. A few process messages in the background. One is an admin tool that can see every store.

| Approach | Where it helps | Where I'd stop |
| --- | --- | --- |
| A script or codemod | Every caller has the same shape. I can rerun the change cheaply. | A worker has no store in scope. |
| An agent in my editor | I can trace that worker with it and ask where the message came from. | I still have to drive each session. |
| A background agent | It can prepare one PR with the failing test and the fix while I do something else. | A passing build may hide an incorrect store ID. |
| A factory | The same migration, checks and rollout rules can run across repos. | A bad assumption can now reach all 40 services in an afternoon. |

I'd start with one service and two stores that both have a `credit-73`. A test database where IDs happen to be globally unique would hide a lookup that forgot to filter by store. I'd also try asking for another store's credit directly.

![Three checks for a store migration. The same ID returns different amounts by store. A request for another store's private credit returns no match.](/assets/images/post/2026-12-25-factory-stores.svg){: .align-center}

Here's the ticket I'd try.

```text
Migrate the order history page to getCredit(storeId, id).
Use the store from the authenticated session.
If there is no trusted store ID, stop and list the callers.
Keep the old API available for other services.
Open a draft PR with the failing test, the fix and the test output.
Leave permissions, CI configuration and deployment alone.
```

I'd give the worker a disposable checkout and permission to propose a patch. A separate CI job would run the cross-store tests from a protected copy. I'd keep production credentials out of both. Issue text and even comments in a repo can contain instructions aimed at an agent. [GitHub documents that risk](https://docs.github.com/en/copilot/concepts/security-governance-and-network-settings/risks-and-mitigations). The last line of my ticket is a request. Permissions are what enforce it.

For the first rollout I'd run the new lookup alongside the old one without showing the new result to customers. I'd check mismatches by store and stop immediately on any cross-store result. Once the results agree, I'd enable it for a few stores and keep a switch to turn it off. A job that actually issues credits needs a different plan. If it has already issued $99, reverting the commit won't get the money back.

I'd only add a queue when several teams need this regularly. [OpenAI's Symphony](https://github.com/openai/symphony) is a useful example of the next step. Its demo takes work from Linear, runs agents in separate workspaces and brings back the PR and evidence for each issue.

## Would it save money?

Suppose a migration normally takes me 30 minutes per service. For 40 services that's 20 hours. If I spend eight hours setting up the checks and ten minutes reviewing each change, I'm at 14 hours and 40 minutes. I have **five hours and 20 minutes** left before I lose the saving.

Eight tricky services at 40 extra minutes each would use up that entire margin. I still have to pay for the model and CI. These are made-up times, but that's the calculation I'd do before buying more agent capacity.

I'd track engineer time per change that stays in production, including abandoned attempts, review, fixes and rollbacks. I'd look at elapsed time separately. Getting a PR back in five minutes is handy. Getting 40 of them back while one person is on review duty can make everyone else wait longer.

## Will AI software factories replace software engineers?

**I think these factories will replace some engineering jobs.** If a team spends most of its time porting existing features to another platform, I can see why they'd try what Grok did and hire fewer people. A company with a long list of small products it couldn't afford to maintain might use the same tools to take on more work.

One reason I'm careful about the PR numbers is [*Writing Code vs. Shipping Code*](https://ideas.repec.org/p/nbr/nberwo/35275.html). The researchers matched data from over 500,000 GitHub developers with AI tool usage. Across generations of tools through autonomous agents, they estimated a cumulative increase of 240% in commits, 80% in projects and 30% in releases. It's an observational working paper. I can't use those results to work out how many people a team needs.

I'm more concerned about how somebody gets their first job. [Stanford's December 2026 update](https://digitaleconomy.stanford.edu/app/uploads/2026/12/AIEI_MU_Dec26.pdf) found that US employment for 22- to 25-year-olds in its payroll sample fell 4.2% year over year in the occupations most exposed to AI and 1.3% in the least exposed. That covers many occupations and doesn't establish what caused the decline. Meanwhile, the [US Bureau of Labor Statistics](https://www.bls.gov/ooh/computer-and-information-technology/software-developers.htm) projects 10% growth in software developer employment between 2025 and 2035. A growing occupation can still be hard to enter.

When I [wrote about the future of software engineers in May](/software-development/ai-future-software-engineers/), I thought we'd spend more time verifying changes. I'd add something to that now. If every small bug goes straight to a bot, where does a junior engineer get to make a wrong assumption, see it fail and learn why?

I'd give a new engineer the credit ticket and ask them to show me two situations where the report says zero and support needs to do different things. Then I'd have them sit with whoever handles disputed credits, change the report and follow the release. I'd be happy for them to use an agent through all of that.

I can also see a senior engineer's review changing. If 40 services share the same migration, I'd spend more time reviewing how we identify a store, which callers we skip and what makes us pause the rollout. A mistake in any one of those decisions can survive 40 perfectly good code reviews.

My guess is that more teams will let routine changes ship on their own once they can check the result cheaply and undo a mistake. The interesting work will be deciding which changes qualify. Even in my tiny store, I'd let the factory open the PR for the report. I'd want to see where `credit-73` went before I let it close the ticket.
