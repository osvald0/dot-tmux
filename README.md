# dot-tmux

A tmux workspace for Claude Code, Codex, and opencode: agent status on every tab,
conversation logs, usage popups, and terminal layout restore.

[Setup](#setup) · [Shortcuts](#shortcuts) · [Agent status](#reading-agent-status) · [Session history](#session-history-and-restore) · [Reference](docs/reference.md)

![Task tabs APP-101 Login through APP-105 Settings showing yellow waiting, blue working, green finished, red failed, and gray ready states](docs/images/agent-status.png)

To see your agent sessions on one board, use [Simul](https://github.com/osvald0/simul),
a Mac app that reads the same session registry and jumps to a session's pane.

Images in these docs show tmux views with sample task names and values. See
[capture notes](docs/images/README.md) for their sources. The reference also
shows [conversation logs](docs/reference.md#conversation-logs),
[tab tokens and cost](docs/reference.md#tab-tokens-and-cost),
[account usage](docs/reference.md#account-usage), and
[system usage](docs/reference.md#system-usage).

## Setup

This setup targets macOS. It needs tmux, Git, `jq`, Python 3, and `uv`.
Install [agent-skills](https://github.com/osvald0/agent-skills)' global tools for
the session registry, and add `~/.local/bin` to your `PATH`.
Lazygit is needed for `prefix G`, Neovim for `prefix N`, Ghostty for
`prefix C-e`, and `fzf` with `fzf-tmux` for `prefix u`. Setup downloads plugins
but does not install these tools or the agent CLIs.

From this checkout:

```sh
./setup.sh
```

Setup links the config and helpers, installs the tmux plugins, and connects the
three agents' status hooks. It keeps unrelated hooks and settings and backs up
regular config files before replacing them. Keep this checkout: the installed
files are symlinks to it.

Start a workspace with `tmux new-session -s work`, and reload the config in a
running server with `tmux source-file ~/.tmux.conf`. Restart agent sessions to
load changed hooks; Codex may ask you to trust them. See
[installation and updates](docs/reference.md#installation-and-updates) and
[agent support](docs/reference.md#agent-support).

## Shortcuts

The default prefix is `Ctrl-b`. Press and release it, then press the listed key.

| Keys | Action |
| --- | --- |
| `prefix Space` | Jump to another waiting agent, then a finished one |
| `prefix s` | Browse tmux sessions, windows, and panes |
| `prefix L` | Return to the last tmux session |
| `prefix e` | Toggle the current conversation's logs in a split |
| `prefix W` | Open logs in a new tmux window |
| `prefix C-e` | Toggle logs in a separate Ghostty window |
| `prefix T` | Show the current tab's token usage and cost |
| `prefix v` | Show Claude and Codex account usage |
| `prefix S` | Show CPU, memory, disk, and agent resource usage |
| `prefix G` | Open Lazygit |
| `prefix N` | Open or close notes in Neovim; it keeps its state while closed |
| `prefix u` | Pick and open a URL from the current pane's visible text |
| `prefix [` | Enter copy mode to select text or browse scrollback |
| `prefix y` / `prefix Y` | Copy the current line / pane's working directory |
| `prefix d` | Detach while leaving sessions and agents running |
| `prefix R` | Reload the tmux config |
| `prefix c` | Create a window in the current directory |
| `prefix ,` | Rename the current window, for example `APP-101 Login` |
| `prefix \|` / `prefix -` | Split horizontally / vertically |
| `prefix h/j/k/l` | Move between panes |
| `Option+Shift+Arrow` | Resize the current pane |
| `prefix O` | Sort tabs by name (also automatic) |
| `prefix Ctrl-s` / `prefix Ctrl-r` | Save / restore the terminal workspace |

`prefix s` opens the tmux tree. Expand a session to browse its windows and panes;
the preview below the list shows the selected workspace. See
[navigation, names, and clipboard](docs/reference.md#navigation-names-and-clipboard)
for tree controls, sorting, and copying text.

![Expanded work session with numbered task names and colored activity dots, a collapsed docs session, and window previews](docs/images/session-tree.png)

## Reading agent status

The tab's number block and the dots in `prefix s` show the agent's activity.
In a split window, the tab follows the active pane; expanded pane rows in
`prefix s` show each agent's own state.

| Color | Meaning |
| --- | --- |
| Blue | Working |
| Yellow | Waiting for input or permission |
| Green | Turn finished; returns to ready when focused |
| Red | Turn failed |
| Gray | Ready, or no agent in the pane |

The right side of the status bar shows resource usage at 80% or above. Claude
and opencode can notify you when they need attention; Codex handles its own
notifications. See [notification behavior](docs/reference.md#notifications).

## Session history and restore

| Owner | What it saves |
| --- | --- |
| agent-skills' SQLite registry | Conversation identity, status, project, and delivery-run links |
| Claude, Codex, or opencode | Conversation transcripts |
| tmux-resurrect | Sessions, windows, panes, directories, layouts, and resume commands |

`runs --all` lists saved conversations, including closed panes, and `runs go`
prints the resume command for one with no open pane.

Terminal layouts autosave every 5 minutes. Restore is manual with
`prefix Ctrl-r`; `prefix Ctrl-s` saves at once. Pane contents are not saved.
See [restore troubleshooting](docs/reference.md#restore-troubleshooting) if a
layout or conversation is missing.

## Development

The configuration is in [tmux.conf](tmux.conf), helpers are in [bin/](bin/), and
provider integrations are in [agents/](agents/). See
[checks](docs/reference.md#checks) for the test commands.
