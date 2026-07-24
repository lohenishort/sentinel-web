# Sentinel Web — Plugin Development Guide

*Draft version — subject to change when `sentinel-web-plugins` package implementation is finalized.*

This document describes how to develop custom plugins for Sentinel Web to expand passive crawling, HTML parsing, indexing, and analysis rules.

## Plugin Overview

Plugins allow security, SEO, or infrastructure teams to add targeted passive-integrity rules without editing the core packages of Sentinel Web.

### Capabilities and Sandboxing
In Sentinel Web, plugin execution does not constitute an arbitrary code execution sandbox:
1. Plugins are run in isolated subprocesses or container environments.
2. Plugins do not have default access to the main PostgreSQL database, Redis task streams, or the S3-compatible artifact store.
3. Plugins communicate only via structured stdout/stderr JSON envelopes.

---

## Writing a Plugin

Plugins must inherit from `PluginBase` and implement standard lifecycle hooks.

### Basic Structure Example
```python
from typing import Iterator
from sentinel_web_models import Page, Finding

class ExampleCustomAnalyzerPlugin:
    def get_name(self) -> str:
        return "example-custom-analyzer"

    def analyze(self, page: Page) -> Iterator[Finding]:
        """Perform passive inspection of parsed page data."""
        if "sensitive-keyword" in (page.visible_text or ""):
            yield Finding(
                finding_type="sensitive_leak",
                severity="medium",
                message="Sensitive keywords found in visible content.",
                details={"keyword": "sensitive-keyword"}
            )
```

## Registering Plugins

Plugins are discovered dynamically via package entrypoints or explicit filesystem directory path mapping:

```ini
[project.entry-points."sentinel.plugins"]
example = "example_plugin.analyzer:ExampleCustomAnalyzerPlugin"
```
