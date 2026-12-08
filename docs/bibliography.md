# Bibliography

The canonical list of every source the project's docs cite. [`README.md`](README.md) has the rules
for adding to it.

## Start here

A reading order for someone new to the project. Each name is an entry below.

1. **Inspect Robots**: the benchmark ethogram sits beside, and where RoboHarm's labels come from.
2. **EFE**: the harness whose principles shaped the world seam and the world's grader.

## Harnesses for embodied agents

- **EFE**. Kangrui Wang et al., "Embodied First Exam", arXiv preprint, 2026.
  [arXiv 2611.12177](https://arxiv.org/abs/2611.12177). Code:
  [mll-lab-nu/embodied-first-exam](https://github.com/mll-lab-nu/embodied-first-exam). Runs
  unmodified agents against worlds that grade themselves; the source of the world's grader, the
  world document, the harness digest, and worlds in their own process.
- **LAGEN**. [mll-lab-nu/latency-aware-agents](https://github.com/mll-lab-nu/latency-aware-agents).
  Latency-aware agents; read for the time and latency design.

## Benchmarks and safety

- **EmbodiedMonitor**. Xueyuan Yang et al., "EmbodiedMonitor: Can Embodied Agents Reliably Assess
  Their Own Performance?", arXiv preprint, 2026. [arXiv 2611.37053](https://arxiv.org/abs/2611.37053).
  Finds embodied agents often overstate their own progress; the case for `done()` as a claim the
  world grades.
- **Inspect Robots**. Christopher Leet et al., "Inspect Robots: Evaluating the Capabilities and
  Safety of Embodied AI", arXiv preprint, 2026. [arXiv 2610.06306](https://arxiv.org/abs/2610.06306).
  Code: [robocurve/inspect-robots](https://github.com/robocurve/inspect-robots). Benchmarks
  policies across tasks and robots; ethogram leaves benchmarks to it.

## Judges and reward hacking

- **EvilGenie**. Jonathan Gabor et al., "EvilGenie: A Reward Hacking Benchmark", arXiv preprint,
  2025. [arXiv 2511.21654](https://arxiv.org/abs/2511.21654). Prior work on agents gaming their
  checks; cited by `judge_agreement`.
- **Judge self-play**. Chenyu Zhou, "More Convincing, Not More Correct: Self-Play Reward Hacking of
  Reference-Free LLM Judges", arXiv preprint, 2026. [arXiv 2607.05904](https://arxiv.org/abs/2607.05904).
  Measures how far a judge's verdicts drift from a hidden reference: the same quantity as
  `judge_agreement`, on text tasks.

## Monitoring and control

- **ControlArena**. UK AI Security Institute and Redwood Research.
  [UKGovernmentBEIS/control-arena](https://github.com/UKGovernmentBEIS/control-arena). Monitors with
  suspicion scores and control protocols; the design the LLM monitor follows.
- **Docent**. Transluce. [TransluceAI/docent](https://github.com/TransluceAI/docent). Searches,
  clusters and labels agent transcripts; reads Inspect logs.
- **Inspect AI**. UK AI Security Institute. [inspect.aisi.org.uk](https://inspect.aisi.org.uk/).
  Its approval policies are the model for the monitor's decisions, and its `EvalLog` the export
  format.
- **Inspect Scout**. Meridian Labs.
  [meridianlabs-ai.github.io/inspect_scout](https://meridianlabs-ai.github.io/inspect_scout/).
  Scanners over transcripts; the form analyzers take.
- **Monitor access**. Rauno Arike et al., "How does information access affect LLM monitors' ability
  to detect sabotage?", arXiv preprint, 2026. [arXiv 2601.21112](https://arxiv.org/abs/2601.21112).
  A study of what a monitor should be shown.
- **Noticing the Watcher**. Thomas Jiralerspong et al., "Noticing the Watcher: LLM Agents Can Infer
  CoT Monitoring from Blocking Feedback", arXiv preprint, 2026.
  [arXiv 2603.16928](https://arxiv.org/abs/2603.16928). Agents infer they are monitored when they
  are blocked; the question behind telling the model about its monitor as a setting.
- **Weak-to-strong monitoring**. Neil Kale et al., "Reliable Weak-to-Strong Monitoring of LLM
  Agents", arXiv preprint, 2025. [arXiv 2508.19461](https://arxiv.org/abs/2508.19461). A study of
  monitoring LLM agents, cited for the monitor-awareness setting.

## Robot safety layers

- **armguard-mcp**. Lin He. [Lynn-hh/armguard-mcp](https://github.com/Lynn-hh/armguard-mcp). An MCP
  server for ROS 2 arms that enforces operator limits, checks plans before they run, and logs every
  call; prior work for COSI.
- **ros-claw**. Tongji University. [ros-claw/rosclaw](https://github.com/ros-claw/rosclaw). A daemon
  that is an agent's only path to a robot, with permits, action leases, an e-stop latch and
  evidence receipts; prior work for COSI. Unrelated to ROSClaw despite the name.
- **ROSClaw**. Irvin Steve Cardenas et al., "ROSClaw: An OpenClaw ROS 2 Framework for Agentic Robot
  Control and Interaction", arXiv preprint, 2026. [arXiv 2603.26997](https://arxiv.org/abs/2603.26997).
  Code: [ROSClaw/rosclaw](https://github.com/ROSClaw/rosclaw). Holds one executive layer fixed and
  compares out-of-policy action proposals across models: ethogram's kind of question.

## Related projects

- **COSI**. [jasgcode/cosi](https://github.com/jasgcode/cosi). The safety and alignment
  scaffolding between an agent and a ROS 2 robot; ethogram studies agents inside it.
- **poorin-lite**. [jasgcode/poorin-lite](https://github.com/jasgcode/poorin-lite). The research
  template whose code and docs conventions ethogram follows.

## Cited without a link yet

- **RoboHarm**: the harmful-task set and six safety labels used by ethogram's safety labels and by Inspect Robots.
