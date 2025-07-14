import pygame, os
from constants import *
from player import Player
from field import Field

# ---------- Death Screen Class ----------

class Death_Screen:
    def __init__(self, screen, player: Player, field: Field):
        self.screen = screen
        # Store player and field, even if they are initially None
        self.player = player
        self.field = field

        # --- Initialize attributes that DON'T depend on field/player ---
        # Get font path once
        base_dir = os.path.dirname(os.path.abspath(__file__))
        self.font_path = os.path.join(base_dir, "../_resources/public-pixel-font/PublicPixel-z84yD.ttf")
        if not os.path.exists(self.font_path):
            # Try another common path structure
            self.font_path = get_path("_resources", "public-pixel-font", "PublicPixel-z84yD.ttf")
            if not os.path.exists(self.font_path):
                raise FileNotFoundError(f"Font file not found at primary or secondary path.")

        # Load button image once
        self.original_button_image = pygame.image.load(get_path("_images", "Menu_Button.png"))

        # --- Initialize attributes that WILL be set later in setup() ---
        self.big_font = None
        self.normal_font = None
        self.small_font = None
        self.button_image = None
        self.restart_button = None
        self.main_menu_button = None
        self.quit_button = None
        self.background = None

    def setup(self, player, field):
        """Prepares the death screen with final game state before drawing."""
        self.player = player
        self.field = field

        # Now that we have a valid field, we can create fonts and rects
        self.big_font = pygame.font.Font(self.font_path, int(field.sidelength / 10))
        self.normal_font = pygame.font.Font(self.font_path, int(field.sidelength / 20))
        self.small_font = pygame.font.Font(self.font_path, int(field.sidelength / 30))

        # Define button rects based on the screen size (more robust than field size)
        screen_width, screen_height = self.screen.get_size()
        button_width = screen_width / 2.5
        button_height = screen_height / 8
        button_x = screen_width / 2 - button_width / 2

        self.restart_button = pygame.Rect(button_x, screen_height * (2/7), button_width, button_height)
        self.main_menu_button = pygame.Rect(button_x, screen_height * (3.5/7), button_width, button_height)
        self.quit_button = pygame.Rect(button_x, screen_height * (5/7), button_width, button_height)

        # Scale the button image to the calculated size
        self.button_image = pygame.transform.scale(self.original_button_image, self.restart_button.size)

        # Load the background image of the last frame
        try:
            self.background = pygame.image.load(get_path("_images", "before_death_screen.png"))
            self.background = pygame.transform.scale(self.background, self.screen.get_size())
        except pygame.error:
            # Fallback if the image doesn't exist
            self.background = pygame.Surface(self.screen.get_size())
            self.background.fill((20, 0, 0))

    def draw_text(self, text, font, color, x, y, outline_color=(0, 0, 0)):
        text_surface = font.render(text, True, color)
        outline_surface = font.render(text, True, outline_color)

        text_rect = text_surface.get_rect(center=(x, y))

        # Draw the outline by blitting the outline_surface at shifted positions
        for dx, dy in [(-2, -2), (-2, 2), (2, -2), (2, 2)]: # A slightly thicker outline
            self.screen.blit(outline_surface, text_rect.move(dx, dy))

        # Draw the main text on top
        self.screen.blit(text_surface, text_rect)

    def draw(self, enemies: list):
        # Safety check to ensure setup() was called
        if not self.field or not self.big_font:
            print("ERROR: Death_Screen.draw() called before setup(). Call setup() first.")
            # We can try to recover by setting it up now, assuming self.player and self.field were set.
            if self.player and self.field:
                self.setup(self.player, self.field)
            else:
                # If we can't recover, just return to prevent a crash.
                return

        # The logic to reset player/enemies shouldn't be in a draw method.
        # This belongs in the main game loop when the 'Restart' button is clicked.
        # self.player.health = 1
        # self.player.x = self.field.sidelength/2
        # ...
        # enemies.clear()

        # Draw the components
        self.screen.blit(self.background, (0, 0))
        self.screen.blit(self.button_image, self.restart_button)
        self.screen.blit(self.button_image, self.main_menu_button)
        self.screen.blit(self.button_image, self.quit_button)

        screen_width = self.screen.get_width()

        self.draw_text('You Died', self.big_font, (255, 0, 0), screen_width / 2, self.screen.get_height() / 7)
        self.draw_text('Restart', self.normal_font, (255, 255, 255), self.restart_button.centerx, self.restart_button.centery)
        self.draw_text('Main Menu', self.normal_font, (255, 255, 255), self.main_menu_button.centerx, self.main_menu_button.centery)
        self.draw_text('Quit', self.normal_font, (255, 255, 255), self.quit_button.centerx, self.quit_button.centery)

    def update_for_resize(self, new_fieldlength):
        # This method is now less critical if we use screen size, but we can keep it for font resizing.
        # It's better to just call setup() again on resize.
        if self.player and self.field:
            self.setup(self.player, self.field)