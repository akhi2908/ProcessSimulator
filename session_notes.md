This session started in the AmmoniaSim folder, and Claude Code finds past sessions by the folder they were started in. To come back to it:

cd ~/Downloads/Projects/ProcessSimulator/AmmoniaSim
claude --resume caf8f54b-7b57-4537-baff-ee20714ad83d

Other ways, from that same folder:
- claude --continue reopens the most recent session there. That's this one, unless you start another session in that folder first.
- claude --resume with no ID shows a list of past sessions to pick from.
- Inside a running Claude Code, typing /resume shows the same list.

If you start a fresh session from the repo root (ProcessSimulator/) instead, it reads the root CLAUDE.md, AGENTS.md and ROADMAP.md, so it gets the project context. It won't see this conversation, though, or the memory notes I saved: those are tied to the AmmoniaSim folder. Resuming from AmmoniaSim keeps both.