# Official development data for AI agents

Finding a development indicator should be simple. In practice, the data are
spread across many organisations, APIs and catalogue systems. Similar indicator
names can also hide important differences in definitions, units and methods.

Impact Engines' Development Indicators MCP gives compatible AI assistants one
consistent way to search and retrieve official statistics from sources including
the World Bank, WHO, UNICEF, FAOSTAT, ILOSTAT, IMF, the UN SDG database, UNESCO,
OECD and ADB.

## What is an MCP?

Model Context Protocol (MCP) is a standard way to connect an AI assistant to
external tools and data. It is a little like giving the assistant a specialised
set of search and retrieval functions that it can call while answering a
question.

Without this connection, an assistant may have to rely on general web search or
information learned during training. With the Development Indicators MCP, it can
search the participating data catalogues, read their metadata and request current
observations in a consistent, structured format. The assistant does not need to
learn a different API for every organisation, and the user does not need to know
in advance which organisation publishes the best indicator.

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

### ChatGPT desktop app / Codex

The easiest way is to paste this directly into a Codex chat:

> Install the Development Indicators MCP from https://indicatorsmcp.impactengines.ai/mcp

Codex should guide you through or complete the setup. If that does not work, add
it manually in the ChatGPT desktop app:

1. Open **Settings > Plugins**.
2. Select the **MCPs** tab.
3. Choose **Add > Add MCP server**.
4. Enter `Development Indicators` as the name.
5. Select **Streamable HTTP** as the type.
6. Enter `https://indicatorsmcp.impactengines.ai/mcp` as the server URL.
7. Select **Save**.

No command line or API key is required. Start a new chat if the tools do not
appear immediately, then ask Codex to confirm that the Development Indicators
MCP is connected.

### Claude

The easiest way is to paste this directly into a Claude chat:

> Install the Development Indicators MCP from https://indicatorsmcp.impactengines.ai/mcp

Claude should guide you through or complete the setup. If that does not work,
add it manually in the Claude desktop app:

1. Open **Settings > Connectors**.
2. Select **Add**.
3. Enter `Development Indicators` as the name.
4. Enter `https://indicatorsmcp.impactengines.ai/mcp` as the MCP server URL.
5. Select **Continue**.
6. When Claude asks how to authenticate, select **No sign-in** to finish connecting it.

No command line or API key is required. Ask Claude to confirm that the
Development Indicators tools are available if you want to check the connection.

Other clients that support remote MCP servers can connect to the same URL using
Streamable HTTP.

## How to ask it questions

Once connected, Codex or Claude may select the MCP automatically when a question
clearly asks for development statistics. For more reliable results, start with
**“Using the Development Indicators MCP…”**. You do not normally need to name a
data source—the MCP can search across sources and explain the available matches.

## Example prompts

> Using the Development Indicators MCP, find annual GDP growth for Ghana, Kenya
> and Uganda from 2019 to 2024. Choose an appropriate official series and include
> its source, definition, units and citations.

> Using the Development Indicators MCP, find official maize production data for
> Uganda and Kenya from 2020 to 2023. Explain which source and series you selected,
> and preserve units, flags and source links.

> Using the Development Indicators MCP, compare the latest suitable unemployment
> indicators for Ghana and Kenya. Explain the source selected and any differences
> in frequency, definition or dimensions before comparing the values.

> Search the available official sources for maternal mortality indicators. Show
> the strongest matches and explain why similarly named series may not be directly
> comparable.

> Using the Development Indicators MCP, retrieve the latest official population
> observations for Côte d'Ivoire, Tanzania and the United States. Include the
> selected series, year, unit and citation.

## Open source

The complete source code is being released under the permissive MIT License. You
can inspect the adapters and safeguards, contribute improvements, fork the project,
or host your own copy with Docker or Cloudflare Workers.

GitHub: **[public repository link to be added when publishing is complete]**

The hosted service is currently a public beta. Feedback on indicator discovery,
metadata quality, source coverage and real research workflows is welcome.
