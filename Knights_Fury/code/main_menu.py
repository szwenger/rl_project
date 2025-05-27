import pygame, random, math, os, numpy as np
from constants import *

# ---------- Main Menu Class ----------

class MainMenu:
    def __init__(self, screen_width, screen_height):
        self.width = screen_width
        self.height = screen_height
        self.size = (self.width, self.height)
        self.time = 0
        self.amplitude = 1.5
        self.frequency = 0.1
        self.sin_table = np.sin(np.arange(0, 360, 1) * self.frequency) * self.amplitude

        # Load and scale assets once
        base_dir = os.path.dirname(os.path.abspath(__file__))
        font_path = os.path.join(base_dir, "../_resources/public-pixel-font/PublicPixel-z84yD.ttf")
        if not os.path.exists(font_path):
            raise FileNotFoundError(f"Font file not found: {font_path}")

        self.font_size = int((1 / 15) * self.height)
        self.font = pygame.font.Font(font_path, self.font_size)

        self.background = pygame.transform.scale(menu_background, self.size)
        self.background_grasslayer = pygame.transform.scale(menu_background_grasslayer, (int(self.width * 1.1), int(self.width * 1.1)))

        self.button_background = pygame.transform.scale(menu_button, (int((1 / 3) * self.width), int((1 / 7) * self.height)))

        # Precompute button positions
        self.start_rect = pygame.Rect((int((1 / 3) * self.width), int((1 / 7) * self.height)), self.button_background.get_size())
        self.options_rect = pygame.Rect((int((1 / 3) * self.width), int((3 / 7) * self.height)), self.button_background.get_size())
        self.quit_rect = pygame.Rect((int((1 / 3) * self.width), int((5 / 7) * self.height)), self.button_background.get_size())

        # Background animation variables
        self.background_grasslayer_x = -50
        self.background_grasslayer_y = 0
        self.time = 0
        self.amplitude = 1.5
        self.frequency = 0.1

    def draw_button(self, screen, rect, text):
        screen.blit(self.button_background, rect.topleft)
        text_surface = self.font.render(text, True, (0, 0, 0))
        text_rect = text_surface.get_rect(center=rect.center)
        screen.blit(text_surface, text_rect.topleft)

    def draw(self, screen, menu_shown, opened_game):
        # Draw background
        screen.blit(self.background, (0, 0))

        # Animate grass layer and use precomputed sinusoidal values
        self.time = (self.time + 1) % 360
        self.background_grasslayer_x += self.sin_table[self.time]
        screen.blit(self.background_grasslayer, (self.background_grasslayer_x, self.background_grasslayer_y))

        # Draw buttons
        self.draw_button(screen, self.start_rect, "Start")
        self.draw_button(screen, self.options_rect, "Options")
        self.draw_button(screen, self.quit_rect, "Quit")

    def update_for_resize(self, new_screen_width, new_screen_height):
        self.__init__(new_screen_width, new_screen_height)