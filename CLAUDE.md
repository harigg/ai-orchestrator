# AI Orchestrator — Claude Code Guide

## What this project is
A multi-agent implementation system. Plane tickets assigned to the "orchestrator" member
trigger a pipeline: Requirements + Architect + Security agents analyse the ticket in parallel,
then Coder/Tester/Docs agents write files via `write_file` tool calls, which are committed
to a feature branch and opened as a GitHub PR. Slack/WhatsApp notifications sent on completion.

## Architecture
```
app.plane.so ticket (assigned to orchestrator member)
    ↓ webhook → /webhook/plane
webhook-receiver (FastAPI, port 8080 in k8s, NodePort 30500)
    ↓
ImplementationOrchestrator (agents/orchestrator/main.py)
    ├── parallel: RequirementsAgent, ArchitectAgent, SecurityAgent
    └── sequential: CoderAgent → TesterAgent → DocsAgent
    ↓
GitClient: clone target repo → feature branch → commit → push
GitHubClient: create PR
PlaneClient: update ticket state → "In Review" + PR link comment
Notifier: Slack + WhatsApp
```

## Tech stack
- **Runtime:** Python 3.12, FastAPI, uvicorn
- **LLM:** Gemini via LiteLLM (`GOOGLE_API_KEY`) — no Anthropic API
- **k8s:** minikube profile `ai-company`, namespace `agents`
- **Notifications:** Slack webhook, Twilio WhatsApp
- **Memory:** Mem0 cloud (`MEM0_API_KEY`, user_id=hari)
- **Project mgmt:** Plane cloud (app.plane.so)

## File structure
```
agents/
  orchestrator/main.py   ← ImplementationOrchestrator — full pipeline
  architect/main.py      ← analysis: design plan
  requirements/main.py   ← analysis: acceptance criteria
  security/main.py       ← analysis: security constraints
  coder/main.py          ← implementation: write_file tool calls
  tester/main.py         ← implementation: write test files
  docs/main.py           ← implementation: update docs
shared/lib/
  base_agent.py          ← LiteLLM+Gemini base, collect_file_writes()
  plane_client.py        ← Plane REST API + extract_repo_url()
  git_client.py          ← clone/branch/commit/push via subprocess_exec
  github_client.py       ← GitHub REST API + create_pr()
  notifier.py            ← Slack + WhatsApp
webhook-receiver/
  main.py                ← FastAPI app
  routes/plane.py        ← Plane webhook handler (triggers orchestrator)
  routes/github.py       ← GitHub webhook handler (PR review, optional)
infrastructure/k8s/manifests/agents.yaml  ← k8s deployment + secrets template
```

## Critical conventions

### No secrets ever
- All credentials via `os.getenv()` only — never hardcoded
- `.env` is gitignored — use `.env.example` with placeholder values
- k8s secrets use `REPLACE_WITH_*` placeholders in YAML — real values set via `kubectl create secret`

### Repo URL in Plane tickets
The orchestrator extracts the target repo from ticket description. Convention:
```
repo: https://github.com/owner/repo
```
The `extract_repo_url()` function in `shared/lib/plane_client.py` handles parsing.

### Agent output format
- Analysis agents (`architect`, `requirements`, `security`): return markdown text via `think()`
- Implementation agents (`coder`, `tester`, `docs`): call `write_file(path, content)` tool — collected by `collect_file_writes()`

### Git operations
`GitClient` in `shared/lib/git_client.py` uses `asyncio.create_subprocess_exec` (list args, no shell=True). Token injected into remote URL only in subprocess args — never logged or written.

## Key commands

### Build & deploy
```bash
# Build image into minikube daemon (no Harbor needed)
eval $(minikube -p ai-company docker-env)
docker build -t ai-orchestrator:latest -f webhook-receiver/Dockerfile .

# Apply k8s manifest (ALWAYS get approval before running)
kubectl --context ai-company apply -f infrastructure/k8s/manifests/agents.yaml

# Check pod status
kubectl --context ai-company get pods -n agents
kubectl --context ai-company logs -n agents deploy/webhook-receiver -f
```

### Secrets (ALWAYS get approval, never auto-run)
```bash
kubectl --context ai-company create secret generic agent-secrets -n agents \
  --from-literal=GOOGLE_API_KEY="$GOOGLE_API_KEY" \
  --from-literal=GITHUB_TOKEN="$GITHUB_TOKEN" \
  ...
```

### Expose webhook locally
```bash
kubectl --context ai-company port-forward svc/webhook-receiver 8080:8080 -n agents &
ngrok http 8080
# Set ngrok URL as Plane webhook: <ngrok-url>/webhook/plane
```

### minikube
Always include `-p ai-company` flag:
```bash
minikube status -p ai-company
minikube -p ai-company docker-env
```

## k8s context
Always use `--context ai-company` for all kubectl commands.
Namespace for agents: `agents`.

## Rules
- Explain what you're doing as you do it — don't just deliver final output silently
- Never auto-run `kubectl apply`, `kubectl delete`, `helm install`, `helm upgrade` — always show command and get approval
- Never commit secrets — scan before every commit
- Keep agents focused: analysis agents return text, implementation agents call write_file
- Gemini flash for fast/cheap agents, Gemini Pro for complex reasoning (orchestrator, coder)
