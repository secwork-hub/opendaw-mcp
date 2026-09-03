# Agent Skills

2 bundled skill docs that teach LLM agents how to use opendaw-mcp effectively.

## What are skills?

Skills are markdown documents that provide procedural knowledge to LLM agents.
They're not runtime code — they're documentation that an agent loads when it
needs to understand how to accomplish a specific task.

## Available skills

| File | Skill name | Description |
|------|------------|-------------|
| `SKILLS/audio-engineer-methodology.md` | `opendaw-audio-engineer` | FET vs VCA compression, reading crest factor, mix-readiness checks, genre-specific decisions |
| `SKILLS/workflow-recipes.md` | `opendaw-workflow-recipes` | End-to-end recipes: Suno remix, diagnose+fix, master for platform, stem-based mixing |

Both carry YAML frontmatter (`name`, `description`), so an agent runtime that
discovers skills by frontmatter can load them straight from `SKILLS/`.

## Using skills with an MCP client

The skill markdown files can be loaded directly into any LLM context as
system prompts or reference documents:

```python
# Load a skill as context
with open("SKILLS/workflow-recipes.md") as f:
    recipes = f.read()

# Pass to your LLM as system context
system_prompt = f"""
You are a music production assistant.
Use the following workflow recipes:

{recipes}
"""
```

## Skill structure

Each skill doc contains:

- **Trigger conditions** — when to use this skill
- **Numbered steps** — exact workflow with tool calls
- **Pitfalls** — common mistakes and how to avoid them
- **Verification** — how to confirm the result is correct

## Example: the Suno remix recipe

`SKILLS/workflow-recipes.md` §1 walks the full pipeline: download the track →
`separate_stems` (bs6, six stems) → place each stem on its own track →
`detect_bpm`/`set_bpm` → add new instruments → per-role chains → 
`render_and_analyze` → `auto_master(platform=...)` → `render_full`.

This is a unique workflow that combines AI music generation with DAW-based
production — no other tool provides this pipeline.
