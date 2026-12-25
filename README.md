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

For your own runs, copy `.env.example` to `.env`, put in a Google or OpenAI key, and start it with `uv run --env-file .env uvicorn team.app:app`. Then replace the files in `company/` with your own documents, as text files ending in `.md`.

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

## Use the tender search in Claude

The search is also an MCP server and needs no key:

```sh
claude mcp add tenders -- uv run --directory /path/to/tender-team python -m team.mcp_server
```

## Limits

- It reads the official notice, not the buyer's PDF files. Some buyers put their requirements only there. Then the answer is "unknown" and you get the link.
- Tested with German IT tenders. Other EU countries use the same database, but nobody has checked how well it works there.
- There is no login. It is made for one person on one computer, so do not put it on the internet.
- It is not legal advice. Read the tender yourself before you bid.

## Tests

```sh
uv run pytest && npm --prefix web test
```

The tests need no key and no internet.

The web page with the recording is the content of `web/dist` on the branch `gh-pages`.

Tender data: © European Union, [TED](https://ted.europa.eu). The company "Muster Digital GmbH" is made up. Code: [MIT](LICENSE).
