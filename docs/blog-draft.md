# Building a trustworthy bridge between AI agents and development data

*Draft for Impact Engines — reviewed 12 September 2026*

Ask an AI assistant for a development statistic and it will often produce a plausible answer. The harder questions are: which indicator did it choose, whose estimate is it, what definition and unit apply, and can anyone reproduce the result?

Official development data are abundant, but fragmented. The World Bank, WHO, UNICEF, FAO and other institutions publish thousands of indicators through different catalogues and APIs. Each source has its own identifiers, dimensions and conventions. Two series with almost identical names can measure different things. A value might be nationally reported, estimated from a survey, harmonised by an international agency, modelled, or projected. Those distinctions are not footnotes; they determine whether a comparison is defensible.

Impact Engines is building an open-source Development Data MCP to make those systems safer and easier for AI agents to use.

## What it does

The service acts as a catalogue and routing layer rather than copying every statistical database into one warehouse. An agent can search a common metadata index, inspect candidate definitions, select a source-qualified series, and retrieve observations from the official provider. Results retain the source series code, unit, dimensions, status flags, retrieval time, citation and canonical link.

The first prototype connects live to World Bank Indicators, the WHO Global Health Observatory and UNICEF's SDMX service. A FAOSTAT connector is being prepared with on-demand authentication. It also points researchers towards relevant microdata catalogues—including DHS, MICS, IPUMS and the World Bank Microdata Library—while making clear that downloading microdata and calculating a new estimate is a different task from retrieving a published indicator.

The MCP can already compare source-qualified series side by side. It does not silently collapse them into a single supposedly authoritative number. Instead, it warns when definitions, units or provider multipliers differ and preserves the evidence an analyst needs to decide whether comparison is appropriate.

## Why MCP?

Model Context Protocol gives AI clients a standard way to call external tools. A hosted MCP server can let compatible assistants search and retrieve official statistics without requiring each user—or each agent—to learn several APIs and SDMX query structures.

MCP is only the interface. The important work sits behind it: metadata discovery, validation, source-specific adapters, transparent normalization and provenance. Our goal is not to make an AI sound more confident. It is to make its statistical claims easier to verify.

## Why we are building it

Researchers and development organisations spend considerable time locating the right series, resolving country and indicator codes, and reconstructing citations. AI can reduce that friction, but only if it is connected to authoritative sources and prevented from guessing across ambiguous concepts.

We also see this as a small piece of open digital public infrastructure. A shared, well-tested gateway could support research assistants, country diagnostics, programme design, donor reporting and statistical training. Open source makes the connectors and safeguards inspectable, gives institutions the option to run the service themselves, and allows the development-data community to extend it.

## What comes next

The project is still an alpha. Before calling it production-ready we intend to expand source coverage, improve metadata indexing, add caching and rate limits, test a public hosted endpoint, and publish a benchmark made from realistic multi-source research questions. The benchmark will test not only whether the service returns numbers, but whether it returns the correct definitions, dimensions and citations—and whether it knows when two numbers should not be treated as interchangeable.

We would particularly like to work with national statistics offices, development researchers and civil-society organisations as design partners. The most useful feedback is not “can it find data?” but “does it help analysts reach a defensible answer faster without losing the statistical context?”

Development statistics should be easier for AI systems to use. They should not become easier to misuse. That is the gap we are trying to close.
