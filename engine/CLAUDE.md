# engine — rules + bots (pure Python)
Used by `sim/` (batch) and `server/` (web). Never import from them.

## Contract (implement in `engine/game.py`)
| fn | sig | note |
|---|---|---|
| `new_game` | `(n_players, rng) -> State` | |
| `legal` | `(state) -> list[Action]` | actions are hashable + JSON-serialisable |
| `apply` | `(state, action, rng) -> State` | returns new state; raises on illegal |
| `current` | `(state) -> int` | seat to act |
| `is_over` | `(state) -> bool` | |
| `scores` | `(state) -> list[int]` | |
| `to_json` | `(state) -> dict` | public view for web |
State = frozen dataclass. All randomness via passed `random.Random`. All constants from `SPEC`.

## Bots
`bots/<name>.py`, implements `bots.base.Bot`, registered in `bots/__init__.py:BOTS`.
