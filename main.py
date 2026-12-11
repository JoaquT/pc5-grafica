# /// script
# dependencies = [
#     "pygame-ce",
# ]
# ///

import asyncio
import sys

import pygame

if sys.platform == "emscripten":
    try:
        import platform

        platform.window.canvas.style.imageRendering = "pixelated"
        platform.window.eval(
            "(function(){"
            "var block=function(e){e.preventDefault();return false;};"
            "window.addEventListener('contextmenu',block,true);"
            "document.addEventListener('contextmenu',block,true);"
            "var c=document.getElementById('canvas')||window.canvas;"
            "if(c){c.addEventListener('contextmenu',block,true);c.oncontextmenu=block;}"
            "})();"
        )
    except Exception:
        pass

from game import Game


async def main() -> None:
    game = Game()
    await game.run_async()


asyncio.run(main())
