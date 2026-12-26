<p align="center"><img src="docs/hero.svg" alt="priorauth-copilot: every answer cites the note, every doubt goes to a person" width="100%"></p>

<p align="center">
<a href="https://github.com/harshita-phulwani/priorauth-copilot/actions/workflows/ci.yml"><img alt="CI status" src="https://github.com/harshita-phulwani/priorauth-copilot/actions/workflows/ci.yml/badge.svg"></a>
<img alt="python: 3.11+" src="https://img.shields.io/badge/python-3.11%2B-3776ab?style=flat-square">
<img alt="dependencies: none" src="https://img.shields.io/badge/dependencies-none-2ea44f?style=flat-square">
<img alt="cost: free" src="https://img.shields.io/badge/cost-free-2ea44f?style=flat-square">
<img alt="license: MIT" src="https://img.shields.io/badge/license-MIT-555?style=flat-square">
</p>

**Prior authorization asks one question: does the note support the request?** priorauth-copilot checks a clinical note against a payer's criteria, points to the exact words behind each answer, and hands anything unclear to a person. It cannot deny care.

> [!WARNING]
> **This is a research demo, not for clinical use.** On wording it had never seen, it read only 18 of 40 phrases correctly. All notes and policies here are invented.

<p align="center"><img src="docs/review.png" alt="Review page: criteria with met and not met marks beside the note with highlighted evidence" width="85%"></p>

## Results

<p align="center"><img src="docs/results.svg" alt="Bar chart: 100 percent correct on synthetic notes, 45 percent on 40 unseen phrasings, keyword matching 42 percent on synthetic notes" width="100%"></p>

- **9,000 synthetic notes.** It approved 0% of requests that should not pass. Keyword matching approved 71%. I wrote both the notes and the rules, so treat this as a ceiling.
- **40 harder phrasings**, written after the rules were finished and never used to tune them. 12 of the mistakes found support that was not there, which is the dangerous kind. "Allergic to ibuprofen" was read as having tried it.

Every phrase is in [challenge.json](benchmarks/challenge.json), and every mistake is listed in [results.json](benchmarks/results.json).

## Quick start

```sh
pip install git+https://github.com/harshita-phulwani/priorauth-copilot
priorauth-copilot demo
```

```text
MRI of the lumbar spine: APPROVE

[x] Conservative care failed
  [x] Low back pain for at least 6 weeks (about 9 weeks, needs 6)
        "Patient reports low back pain for 9 weeks, worse when sitting." at 36-49
  [x] At least 6 weeks of physical therapy (about 8 weeks, needs 6)
        "Completed 8 weeks of physical therapy without relief." at 104-120
```

## How it works

```mermaid
flowchart LR
  A[Note] --> B[Find facts<br/>with exact positions]
  B --> C[Denied? Planned? Unsure?<br/>About a relative? How long?]
  P[Policy as a tree<br/>of criteria] --> D{Met?}
  C --> D
  D -->|yes, with citations| E[Recommend approval]
  D -->|no or unknown| F[Person reviews,<br/>gaps listed]
```

It uses rules rather than a language model. That makes it easy to audit and unable to invent evidence. It is also why unfamiliar wording defeats it.

## Use your own policy

```sh
priorauth-copilot review note.txt --policy lumbar-mri --html review.html --appeal letter.txt
priorauth-copilot review note.txt --policy my-policy --policies my-policies.json --json
```

Copy [policies.json](src/priorauth/data/policies.json) to start. A criterion can require a concept, a minimum duration, a minimum measurement or an absence. The appeal letter is a draft that quotes the note and lists what is missing.

## Limits

- It knows 10 concepts and one measurement, in English only.
- The clearest next step is a language model that proposes facts, with this code still checking that every quote exists.
- Never put real patient data in a public repository or issue.

## Development

```sh
git clone https://github.com/harshita-phulwani/priorauth-copilot
cd priorauth-copilot
pip install -e .
python -m unittest discover -s tests
python benchmarks/run.py          # rewrites benchmarks/results.json
```

The parts: [extract](src/priorauth/extract.py), [decide](src/priorauth/decide.py), [report](src/priorauth/report.py), [synth](src/priorauth/synth.py).

## License

[MIT](LICENSE)
