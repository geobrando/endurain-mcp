# endurain-mcp

MCP server for [Endurain](https://github.com/endurain-project/endurain) – a self-hosted fitness tracking platform.

Exposes the Endurain **v0.21** REST API as MCP tools over **stdio**, installable with `uvx`.
It authenticates with an Endurain API key. Endurain versions before v0.21 are not supported.

## Installation & usage

### With uvx (recommended)

```bash
uvx --from git+https://github.com/geobrando/endurain-mcp.git endurain-mcp
```

### With Claude Desktop / any MCP client

Add to your MCP client config:

```json
{
  "mcpServers": {
    "endurain": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/geobrando/endurain-mcp.git", "endurain-mcp"],
      "env": {
        "ENDURAIN_BASE_URL": "http://localhost:8080",
        "ENDURAIN_API_KEY": "endurain_..."
      }
    }
  }
}
```

## Configuration

| Environment variable | Required | Description                         |
|----------------------|----------|-------------------------------------|
| `ENDURAIN_BASE_URL`  | yes      | Base URL of your Endurain instance  |
| `ENDURAIN_API_KEY`   | yes      | Endurain API key (`endurain_...`)   |

## Authentication

Create the key in Endurain under **Settings → Security → API keys**. Creating a key requires
a recent sign-in (step-up), and keys expire after at most 365 days, so plan to rotate it.
The key is sent as `X-API-Key` on every request; there is no login, token refresh or MFA
for the server to handle.

Grant the key the scopes for the tools you want to use. A tool whose scope is missing fails
with a message naming the scope.

| Scope | Tools |
|-------|-------|
| `activities:read` / `activities:write` | Activities, `get_activities_by_gear` |
| `gears:read` / `gears:write` | Gear and gear components |
| `health:read` / `health:write` | Sleep, weight, steps, health targets |
| `account` | `get_me`, goals, default gear |
| `followers:read` / `followers:write` | Followers, follow / unfollow |
| `notifications:read` / `notifications:write` | Notifications |
| `users:read` | `list_users`, `get_user` |

## API behaviour

- **IDs are UUID strings**, activity types are strings (`run`, `trail_run`, ...), and prices
  are sent as decimal strings.
- **Edits and deletes are versioned.** Each one reads the record's current version and sends
  it as `If-Match`. If the record changed in between (HTTP 412), the change is re-applied once
  on the fresh version.
- **Lists return pages** as `{items, total, page, next_page}`. Tools that return a plain list
  (streams, laps, followers, goals) follow every page themselves.
- **`refresh_activities` starts a background job** and waits for it up to `wait_seconds`.
- **Errors** carry the server's problem detail, error type and `request_id`.

## Available tools

### Activities
| Tool | Description |
|------|-------------|
| `list_activities` | Paginated activity list with type, date, name and gear filters |
| `get_activity` | Fetch a single activity by ID |
| `get_activities_count` | Count of activities matching filters |
| `get_activities_this_week` / `get_activities_this_month` | Per-sport distance, time and calorie totals |
| `get_activities_week` | Activities for a relative week (0 = this week) |
| `get_activity_types` | Activity types you have recorded |
| `edit_activity` | Update name, description, notes, type, visibility, gear, hidden flag |
| `delete_activity` | Delete an activity permanently |
| `get_activity_streams` | GPS/sensor stream data |
| `get_activity_laps` | Lap breakdown |
| `get_distance_stats` | Total distance and count for a date range, per type |
| `refresh_activities` | Sync the last 24 h from Strava / Garmin Connect |

### Health
| Tool | Description |
|------|-------------|
| `list_sleep` / `get_sleep` / `create_sleep` / `edit_sleep` / `delete_sleep` | Sleep records |
| `list_weight` / `get_weight` / `create_weight` / `edit_weight` / `delete_weight` | Weight and body composition |
| `list_steps` / `get_steps` / `create_steps` / `edit_steps` / `delete_steps` | Daily steps |
| `get_health_targets` / `edit_health_targets` | Health targets |

### Gear
| Tool | Description |
|------|-------------|
| `list_gears` / `get_gear` | Gear inventory |
| `create_gear` / `edit_gear` / `delete_gear` | Manage gear (by ID or exact nickname) |
| `list_gear_components` / `create_gear_component` / `delete_gear_component` | Component tracking |
| `list_gear_component_types` | Component types valid for each gear type |
| `get_activities_by_gear` | Activities linked to a gear item |

### Users & Social
| Tool | Description |
|------|-------------|
| `get_me` | Your profile |
| `list_users` / `get_user` | Search users by username (3+ characters) |
| `list_followers` / `list_following` | Follower and following lists |
| `follow_user` / `unfollow_user` | Follow, unfollow or withdraw a request |

### Profile & Settings
| Tool | Description |
|------|-------------|
| `list_goals` / `get_goal_progress` / `create_goal` / `delete_goal` | Training goals |
| `get_default_gear` / `set_default_gear` | Per-sport default gear |
| `list_notifications` / `mark_notification_read` | Notification inbox |
| `get_server_settings` | Public server settings |

### Not available with an API key

User administration (`create_user`, `edit_user`, `delete_user`), session management
(`list_sessions`, `delete_session`) and `edit_server_settings` need the `users:write`,
`account:security` or admin scopes, which Endurain never grants to API keys. Use the web
UI for those.

## Development

```bash
uv sync --extra dev
uv run pytest -v
uv run ruff check src tests
uv run ruff format --check src tests
```
