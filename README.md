# Tender team

**A team of AI agents reads a public tender, checks every requirement against your company's documents, argues about it, and tells you if you can bid. You see the proof and decide.**

**[Watch a recorded run in your browser](https://ashhadahsan.github.io/tender-team/#demo)**, half a minute, nothing to install.

![The decision, every requirement with its argument, and the proof next to it](docs/run.png)

A German IT tender has 5 to 30 requirements, hidden in long texts. If you miss one, your offer is thrown out. In the picture, a checker said "met" because it added up the wrong columns. The critic calculated again: 690,000 euros on average, not the 700,000 the buyer wants. So the answer is no.

## Try it

This starts it on your computer:

```sh
git clone https://github.com/ashhadahsan/tender-team && cd tender-team
npm --prefix web ci && npm --prefix web run build
uv run uvicorn team.app:app
```

Open http://127.0.0.1:8000. The recorded run also works there without a key. You need [uv](https://docs.astral.sh/uv/) and Node 24 or newer.

For your own runs, copy `.env.example` to `.env`, put in a Google or OpenAI key, and start it with `uv run --env-file .env uvicorn team.app:app`.

Then open "Your company" and drop in your papers: PDF, Word, Excel, text or photos. An AI model reads scans, and the page asks you to compare the numbers. Only the text is kept, in the folder `my-company/`, which Git ignores. Until your first file is in, the agents work for a made-up example company.

**Your documents go to the AI company whose key you use.** One run costs about 5 to 15 US cents with Gemini 3.8 Flash (December 2026) and stops at the limit in `RUN_LIMIT_USD`.

## How the team works

![The agent flow of one run: twelve checkers at the same time, and five that the critic sent back](docs/flow.png)

| Step | Who | What it does |
|---|---|---|
| Tender | code | Gets the notice from TED, the EU's tender database. Deadline, value and award points are fields there, so no AI is needed |
| Reader | agent | Splits long texts into single questions that can be answered with yes or no |
| Checker | one agent per question, all at the same time | Looks for the answer in your documents and copies the line that proves it |
| Quote check | code | Every quote must be in the file, word for word. An invented quote goes back |
| Critic | agent, on a second model if you like | Sees the verdict and the quotes, but not the reasoning. Tries to prove it wrong. At most two rounds, then the question stays open for you |
| Rule | code | One "must" that cannot be fixed means no. No AI model decides this |
| Writer | agent | Explains the decision. A sentence that names no checked requirement is not shown |
| You | a person | Approve it, send one answer back with a note, or change it |

- **It can wait.** Every step is saved. Close the browser or stop the server, and the run goes on later. Finished checks are not paid twice.
- **It can only read.** Tender texts come from strangers and could hide orders to the AI. No agent has a tool that sends, writes or deletes.
- **It finds tenders too.** A scout searches TED with its own search words and picks what fits your profile.

Built with LangGraph, LangChain, FastAPI, React and Tailwind.

## After the check

![The track record: win rate, offers, deadlines, cost, and what stops the company most](docs/record.png)

- **Open problems.** One list of everything that can still be solved, the nearest deadline first. An agent writes the paper that helps most: a statement to sign, or an email to the insurer. What your files do not prove becomes a gap to fill, and code marks every number that is in none of your files. You sign and send it yourself. Then the point is checked again.
- **Track record.** Offer sent, won, lost, or no offer, and a log of who did what.
- **Numbers.** Win rate, value, deadlines, cost per tender and what stops you most. Also how often you had to correct the agents, so you know how far to trust them. Plain code counts them.

The picture shows a made-up example. [Open it in your browser](https://ashhadahsan.github.io/tender-team/#record).

## Is a team better than one agent?

Often it is not, so I measured it: 42 questions from 7 real tenders, one made-up company with traps in its files (an old register extract, an average that is a bit too low, an expired certificate). "Wrong yes" is the dangerous mistake.

| Checker model | Setup | Right answers | Wrong yes | Cost | Time |
|---|---|---|---|---|---|
| Gemini 3.5 Flash-Lite | one agent | 38 of 42 | 3 | $0.03 | 9 s |
| | team without critic | 40 of 42 | 2 | $0.06 | 11 s |
| | **team** | **41 of 42** | **0** | $0.22 | 50 s |
| Gemini 3.8 Flash | one agent | 42 of 42 | 0 | $0.06 | 22 s |
| | team without critic | 42 of 42 | 0 | $0.14 | 26 s |
| | team | 42 of 42 | 0 | $0.27 | 55 s |

The critic was Gemini 3.8 Flash each time.

- **With a small model, the critic is worth it.** It removed every wrong yes.
- **With a strong model, one agent is enough for these questions,** and it costs a quarter. That was also true when its 8 files were hidden between 142 others.
- **Does the critic really look?** I turned all 42 right answers into wrong ones. The critic noticed 41, and every wrong yes was among them.

What this does not show: these are single runs, so one or two answers more or less can be chance. I wrote the questions and the right answers myself. And 42 questions are too easy for the strong model to show a difference.

Run it yourself with `uv run --env-file .env python -m evals.run team no-critic single`.

## Use it from Claude Code

The running app is also an MCP server. Claude Code and the web page work on the same tenders:

```sh
claude mcp add --transport http tenders http://127.0.0.1:8000/mcp
```

Then ask, for example:

- "Find open tenders for mobile apps and check the best one."
- "Which problems are the most urgent? Write the papers for them."
- "Here is our new insurance as a PDF. Add it and check that point again."
- "We won the tender in Leipzig. Save it and show me our win rate."

It has 11 tools: search, read, check, show a check, open problems, write a paper, check again, save a result, track record, and your company files. **There is no tool to approve a decision.** Only a person can do that, on the web page. The page also marks every note and file that came from Claude Code, and Claude Code cannot replace a file that you added. Searching and reading need no key.

## Limits

- It reads the official notice, not the buyer's PDF files. Some buyers put their requirements only there. Then the answer is "unknown" and you get the link.
- Tested with German IT tenders. Other EU countries use the same database, but nobody has checked how well it works there.
- A photo or scan is only as good as the AI model that reads it. Compare the numbers, because the agents trust them.
- There is no login. It is made for one person on one computer, so do not put it on the internet.
- It is not legal advice. Read the tender yourself before you bid.

## Tests

```sh
uv run pytest && npm --prefix web test
```

The tests need no key and no internet.

The public web page is the content of `web/dist` on the branch `gh-pages`.

Tender data: © European Union, [TED](https://ted.europa.eu). The company "Muster Digital GmbH" is made up. Code: [MIT](LICENSE).
