# Terminal capture notes

These PNGs capture the running tmux interfaces with sample task names, messages,
and values. Terminal cells are rendered as PNGs with JetBrains Mono; these are
not desktop screenshots. The captures preserve the actual popup borders,
dimensions, labels, spacing, and source tags. There are no added title banners.
Popups use Catppuccin Mocha over a Dracula terminal background.

| Image | Source |
| --- | --- |
| [Session picker](session-picker.png) | The installed agent-skills `runs popup`, using an isolated SQLite registry and temporary tmux server |
| [Session tree](session-tree.png) | The `prefix s` binding in [tmux.conf](../../tmux.conf), with sample sessions and pane activity |
| [Run details](run-details.png) | The session picker popup after `d` on the highlighted first row, with a stubbed `gh` returning a merged PR and an open one with a failed check and two open threads |
| [Agent status](agent-status.png) | The same server's status bar, showing four activity colors and the red `Runs` block for a blocked run |
| [Conversation logs](conversation-logs.png) | The running [tmux-agent-logs](../../bin/tmux-agent-logs) viewer, reading sample transcript and task files |
| [Tab usage](tab-usage.png) | [tmux-agent-usage-popup](../../bin/tmux-agent-usage-popup) in its configured 36 by 14 popup, with sample Claude pane values |
| [Account usage](account-usage.png) | [tmux-ai-usage](../../bin/tmux-ai-usage) in its configured 54 by 13 popup, with sample Claude monthly and daily spend and Codex weekly usage |
| [System usage](system-usage.png) | [tmux-system-usage](../../bin/tmux-system-usage), using the sample process and machine values from [system-usage.sh](../../tests/system-usage.sh) |

The tmux captures load the repository's bindings and formats with the installed
Mocha palette. Plugin startup, automatic hooks, and live system polling are
disabled in the temporary server. The account example follows the Spend, Today,
and Weekly layout, using temporary cached responses with dummy values. No real
conversations, account amounts, or credentials are included.

When refreshing an image, run the full interface in tmux with isolated sample
data. Match the account's displayed fields before replacing amounts and limits.
Keep the configured popup size, borders, colors, and default controls. Use
descriptive task names in the picker, tree, and tabs. Check readability at the
width used in the docs, and update the alt text if the example changes.

[capture.py](capture.py) redraws the session picker, run details, and agent
status images this way. After a change to the `runs` output or the status bar,
run `uv run docs/images/capture.py` from the checkout; it needs agent-skills'
`runs` in `~/.local/bin` and the installed Catppuccin theme. It pins the clock
`runs` reads to a fixed time, so the durations stay the same and an unchanged
image comes out byte for byte identical.
