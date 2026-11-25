"""Spike: a pygame-ce window drawn through SDL's renderer (SCALED), at 60 FPS."""

import os
import sys

os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"
import pygame

pygame.init()
flags = pygame.SCALED if "--scaled" in sys.argv else 0
screen = pygame.display.set_mode((800, 600), flags, vsync=0)
print(
    "driver info:", pygame.display.get_driver(), pygame.version.ver, pygame.version.SDL, flush=True
)
clock = pygame.time.Clock()
while True:
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            sys.exit(0)
    screen.fill((30, 60, 90))
    pygame.display.flip()
    clock.tick(60)
