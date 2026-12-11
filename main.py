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
        platform.window.canvas.oncontextmenu = lambda _evt=None: False
    except Exception:
        pass

from game import Game


async def main() -> None:
    game = Game()
    await game.run_async()


asyncio.run(main())
