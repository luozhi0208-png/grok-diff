# grok-diff

Zero-bloat `git diff` and pull-request code reviewer powered by the **xAI Grok `/v1/responses` API** with strict JSON Schema structured outputs.

## Why

- **Structured, CI-ready output**: Enforces a strict JSON schema (`summary`, `severity`, `file`, `line`, `issue`, `suggestion`) so findings render cleanly in terminal, Markdown PR comments, or JSON pipelines.
- **Size-bounded batching**: Automatically splits large multi-file diffs into safe character budgets.
- **Minimal dependencies**: Python 3.9+ and `requests` only.

## Install

```bash
git clone https://github.com/luozhi0208-png/grok-diff.git
cd grok-diff
pip install -r requirements.txt
pip install -e .
export XAI_API_KEY="xai-..."
```

## Usage

```bash
# Review unstaged working tree changes
grok-diff

# Review staged changes before committing
grok-diff --staged

# Compare against main and fail CI if any high-severity bug is found
grok-diff --base origin/main...HEAD --fail-on high

# Review a saved patch file as JSON
grok-diff --diff-file patch.diff --format json
```

## Testing

```bash
python -m unittest discover -v
```

## License

MIT
