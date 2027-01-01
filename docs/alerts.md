# Alerts

An alert is a search, a number and some minutes: call me when more than 20 lines fit `service:shop status:error` in 5 minutes. Make one on the page **Alerts**, or let [your agent](ai-agents.md) do it.

<picture><source media="(prefers-color-scheme: dark)" srcset="alerts-dark.png"><img src="alerts.png" alt="Two alerts of a made-up company. One of them is going off, because a cellar gets warm"></picture>

Bloodsaw counts every 10 seconds. When there are more lines than you said, it calls your webhook once, and once more when it is over. If nobody answers, it tries again every 10 seconds until somebody does, also when the alert is over by then. The page says what is wrong.

The webhook gets a `POST` with this:

```json
{
  "text": "Failed checkouts: 34 lines in 5 minutes, and the limit is 20. https://logs.yourcompany.com/?q=…",
  "content": "Failed checkouts: 34 lines in 5 minutes, and the limit is 20. https://logs.yourcompany.com/?q=…",
  "status": "alert",
  "alert": { "id": 1, "name": "Failed checkouts", "query": "service:shop status:error", "more_than": 20, "minutes": 5 },
  "count": 34,
  "at": "2026-12-31T10:11:12.000Z",
  "link": "https://logs.yourcompany.com/?q=…"
}
```

`status` is `recovered` when it is over. Slack and Mattermost show `text`, and Discord shows `content`, so the address of a webhook from one of them works as it is. The link leads to the lines.

There is no alert for the opposite, such as no lines at all, and none that mails or calls you by itself. Point the webhook at the program that you use for that.
