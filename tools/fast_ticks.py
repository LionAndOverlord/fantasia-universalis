"""An interface file that switches off GameStateTick.RenderFrameIfNeeded when the map opens.

Debug tweaks are console commands, and interface files may run console commands, so no clicking is needed.
debug.log then says "console_success: Disabled". The state can run only one command.
It works only with graphics: with -nographics the game never creates its interface.
"""
from paths import GAME_DIR

COMMAND = "GameStateTick.RenderFrameIfNeeded"
ANCHOR = '\ttype topbar = widget {\n\t\tname = "HUD TopBar"\n'


def generate(command=COMMAND):
    rel = "in_game/gui/hud_topbar.gui"
    text = (GAME_DIR / rel).read_text(encoding="utf-8-sig").replace("\r\n", "\n")
    if text.count(ANCHOR) != 1:
        raise SystemExit(f"{rel} has changed; fix ANCHOR in tools/fast_ticks.py")
    actions = f"\t\t\t\ton_start = \"[ExecuteConsoleCommand('{command}')]\""
    widget = f"""
		widget = {{
			name = "fu_fast_ticks"
			size = {{ 1 1 }}
			state = {{
				name = fu_run
				trigger_on_create = yes
				duration = 1
{actions}
			}}
		}}
"""
    return {rel: text.replace(ANCHOR, ANCHOR + widget)}
