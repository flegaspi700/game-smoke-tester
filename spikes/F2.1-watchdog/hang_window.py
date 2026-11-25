"""Spike: a pygame window that stops taking messages at 3 s for 10 s, then runs 5 s more.

Launched by check.py hang, which watches IsHungAppWindow on it.
"""

import os
import time

os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"
import pygame

pygame.init()
screen = pygame.display.set_mode((800, 600))
clock = pygame.time.Clock()
opened = time.monotonic()
hung = False
while time.monotonic() - opened < 18:
    if not hung and time.monotonic() - opened >= 3:
        hung = True
        time.sleep(10)  # no event pumping: Windows should call the window hung after 5 s
    pygame.event.get()
    screen.fill((30, 60, 90))
    pygame.display.flip()
    clock.tick(60)
pygame.quit()
