# After Hours — opendaw-mcp pilot

An AMEOBIUS visual system for repository surfaces. This is an identity treatment, not a UI screenshot or a new product capability.

## Tokens

| Role | Value |
|---|---|
| Canvas | `#101113` |
| Surface | `#1b1e24` |
| Main text | `#f2f3ed` |
| Secondary text | `#c3c9d5` |
| Electric blue | `#234cf3` |
| Blue text on dark | `#a3bfff` |
| Meaningful rule | `#626b7b` |

Use white on electric blue, light blue on charcoal. Do not use electric blue for small text on charcoal. Use the blue as identity, never as proof of success. Normal-text token pairs must meet WCAG AA.

Typography: Arial/Helvetica/system sans. Bold display type, normal body. One type family, no glow, gradients or decorative badges. Use a 8 px spacing base and a 64 px safe margin for wide artwork. Use words as well as colors to distinguish project roles.

## Assets

- `assets/brand/readme-cover.svg`: 1600 × 560, README hero.
- `assets/brand/avatar.svg`: 512 × 512, project-avatar source.
- `assets/brand/social-preview.svg`: 1280 × 640, social-preview source.

The SVG files are editable sources with opaque backgrounds, so contrast does not depend on GitLab's light or dark theme. Tested PNG exports (readme-cover.png, avatar.png and social-preview.png) are delivered separately in the pilot artwork package, not committed by this MR. The GitLab MCP commit transport stored base64-encoded PNG input as text during the first attempt; this clean replacement deliberately commits text-only vector sources. Rasterize each SVG at its native dimensions after editing; verify that glyphs and safe areas have not shifted. Do not add volatile tool counts, release numbers or unverified CI claims to permanent artwork. The bar motif is an abstract project mark, not an actual waveform or benchmark.

The avatar has no small lettering. Verify it at 32 and 64 px and under a circular crop before applying. The artwork is an AMEOBIUS identity, not the upstream openDAW logo.

## README pattern

1. Cover with descriptive alt text and an accessible text heading.
2. One-sentence benefit and a concise factual description.
3. Navigation to setup, the assistant, tools and examples.
4. Honest architecture and runtime requirements.
5. Optional metrics and recognition, subordinate to setup.
6. Keep the working setup, environment tables, development instructions and license intact.

Preserve `REPO-METRICS`, `badges:start` / `badges:end` and the metric badge URL patterns: repository scripts use them. This pilot retains these strings and moves them into a disclosure. The GitHub Actions badge is replaced with a plain local-gate instruction; see the Makefile's account-wide Actions note. This does not claim that the gate was executed or passed.

## Proposed project settings — not applied by this MR

**Description:** MCP server for agent-native control of openDAW: create tracks and notes, route effects, mix, and render audio in headless Chromium.

**Topics (candidate):** `mcp`, `opendaw`, `music-production`, `audio`, `ai-agent`, `python`, `playwright`.

**Avatar candidate:** `avatar.png` from the separately supplied PNG export package (source: `assets/brand/avatar.svg`).

Changing these files does not apply a project avatar or social-preview setting. Legacy `assets/social-preview.svg` and `.png` are preserved unchanged for existing consumers; the new candidate lives under `assets/brand/`. Apply the settings separately only after approval. Existing addresses, visibility, project name, license, upstream attribution and code are unchanged. Do not transplant this project's topics to unrelated repositories.

## Rollout

- Review this pilot before merging; no automatic merge.
- Adapt the system to a contrasting public project before a wider rollout.
- Use a public-only allowlist for portfolio links; verify anonymous availability separately.
- Never commit a private-project inventory into a public repository.
