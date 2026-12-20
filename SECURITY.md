# Security policy

## Supported versions

Security fixes are currently applied to the latest release on the default branch.

## Reporting a vulnerability

Please use GitHub's private vulnerability reporting for this repository where available. Do not include API keys, private prompts, or model outputs in a public issue. If private reporting is unavailable, open a minimal issue asking for a private contact path without disclosing exploit details.

## Data and secrets

PromptGuard sends suite prompts and case variables to the selected model provider. Use synthetic or approved inputs. Provider keys are read from environment variables and are not written to reports. Local cache, result database, and reports can contain model outputs; keep them private and review `.gitignore` before committing artifacts. Pull request comments are public to repository readers and can expose outputs, so only enable them for non-sensitive suites.

PromptGuard does not sandbox YAML-authored model output or third-party code. It does not support arbitrary assertion plugins in this release.
