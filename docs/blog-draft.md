# Official development data for AI agents

Finding a development indicator should be simple. In practice, the data are
spread across many organisations, APIs and catalogue systems. Similar indicator
names can also hide important differences in definitions, units and methods.

Impact Engines' Development Indicators MCP gives compatible AI assistants one
consistent way to search and retrieve official statistics from sources including
the World Bank, WHO, UNICEF, FAOSTAT, ILOSTAT, IMF, the UN SDG database, UNESCO,
OECD and ADB.

## What it does

The MCP lets an AI agent:

- search official indicator catalogues;
- inspect definitions, units and source metadata;
- resolve country names to standard codes;
- retrieve observations directly from publishers;
- compare source-qualified series without silently treating them as equivalent;
- retain citations, provider codes, dimensions and status flags.

It does not invent estimates or merge similar-looking indicators. The aim is to
help an agent reach a traceable answer while preserving the statistical context
needed to assess it.

## Why it is needed

General web search is useful for finding reports, but it is a weak interface for
repeatable statistical work. An AI assistant may select the wrong series, omit a
unit, confuse national and modelled estimates, or provide a number that is hard
to reproduce.

This MCP connects the assistant to official data APIs and returns structured
results with their provenance. It reduces the time spent learning different API
formats without removing the need to check definitions and comparability.

## Set it up

The hosted endpoint is:

`https://indicatorsmcp.impactengines.ai/mcp`

For Codex, run:

```bash
codex mcp add development-indicators --url https://indicatorsmcp.impactengines.ai/mcp
```

Restart Codex, then use `/mcp` to confirm that **Development Indicators** and
its tools are available.

Other clients that support remote MCP servers can connect to the same URL using
Streamable HTTP. No provider credentials are required for the main public data
sources.

## Example prompts

> Find the World Bank GDP growth indicator and return annual values for Ghana,
> Kenya and Uganda from 2019 to 2024. Include units, definitions and citations.

> Find an official FAOSTAT maize production series and retrieve 2020–2023 data
> for Uganda and Kenya. Preserve units, flags and source links.

> Compare suitable unemployment indicators from ILOSTAT for Ghana and Kenya.
> Explain any differences in frequency, definition or dimensions before comparing
> the values.

> Search the available official sources for maternal mortality indicators. Show
> the strongest matches and explain why similarly named series may not be directly
> comparable.

> Resolve Côte d'Ivoire, Tanzania and the United States to the geography codes
> required by the service, then retrieve the latest population observations from
> the World Bank.

## Open source

The complete source code is being released under the permissive MIT License. You
can inspect the adapters and safeguards, contribute improvements, fork the project,
or host your own copy with Docker or Cloudflare Workers.

GitHub: **[public repository link to be added when publishing is complete]**

The hosted service is currently a public beta. Feedback on indicator discovery,
metadata quality, source coverage and real research workflows is welcome.
