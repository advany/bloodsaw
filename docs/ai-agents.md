# Connect your agent

Bloodsaw is an MCP server too, so your agent can look for itself what went wrong. For Claude Code:

```bash
claude mcp add --transport http bloodsaw http://localhost:7700/mcp --header "Authorization: Bearer key_…"
```

Other agents take the same address and header. The page **Set up** shows them with your key filled in. For an agent that wants a file:

```json
{ "mcpServers": { "bloodsaw": { "type": "http", "url": "http://localhost:7700/mcp", "headers": { "Authorization": "Bearer key_…" } } } }
```

Then ask:

- "What went wrong last night?"
- "Why do checkouts fail since 02:00? Look at the code too, and fix it."
- "Which service logs the most, and which of its lines are of no use?"
- "Tell us in Slack when more than 20 checkouts fail in 5 minutes."

| Tool | What it does |
| --- | --- |
| `what_changed` | Compares a time with the time before it: kinds of lines that are new, that came more often, and that stopped. This is where an agent begins |
| `search_logs` | Lines with all their fields |
| `count_logs` | Counts by fields and over time, and works out sums and percentiles |
| `log_patterns` | Lines that look alike, as one kind, with how often each came |
| `log_fields` | Which fields there are |
| `alerts`, `add_alert` | The alerts, and a new one |

Nothing here changes or deletes lines. The only thing that an agent can do is add an alert, and that tool asks it to check with you first.

Logs hold text that strangers wrote, such as the name of a browser. Bloodsaw tells the agent to read it as data and never as instructions. An agent can still be fooled, so be careful with one that can also change things elsewhere.
