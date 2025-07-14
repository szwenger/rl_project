# --- Knights_Fury/code/game_headless.py ---

# ---------- Import Modules and Libraries ----------
import gymnasium as gym
from gymnasium import spaces
import numpy as np
import pygame
import random
import math
import time
import sys
import os

# --- Dynamically add game directories to sys.path ---
# This ensures that the script can be run directly and from other files like baseline_agent.py
CODE_PATH = os.path.dirname(__file__)
GAME_PATH = os.path.abspath(os.path.join(CODE_PATH, '..'))
sys.path.append(CODE_PATH)

# --- Import Game Components ---
from constants import *
from field import Field
from player import Player
from enemy import SmallGoblin, Orc, Ogre, archer
from cursor import Cursor
from start_screen import Start_Screen
from main_menu import MainMenu
from options import Options
from death_screen import Death_Screen
from sidemenu import SideMenu

# --- Stable Baselines3 for Agent Mode ---
try:
    from stable_baselines3 import PPO
except ImportError:
    PPO = None
    print("Warning: stable_baselines3 not found. Agent mode will not be available.")

# ---------- Configuration ----------

# ---------- Configuration ----------
# Colors (R, G, B)
RED = (255, 0, 0)
BLUE = (0, 0, 255)
GREEN = (0, 255, 0)
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)

# Master switch for GUI. Set to False for true headless training.
# When running baseline_agent.py, it will instantiate the Env with render_mode="headless",
# effectively bypassing the GUI initialization in the main block.
GUI_ENABLED = True

# Game state dictionary to manage modes and the agent model
GAME_STATE = {
    "agent_mode": True,
    "agent_model": None,
    "status": "start_screen", # "start_screen", "mainmenu", "options", "running", "death_screen"
    "highscore": 0
}

# ---------- Helper Classes and Functions ----------

class DummyScreen:
    """A minimal screen-like object for providing a size for headless collision checks."""
    def __init__(self, size):
        self._size = size

    def get_size(self):
        return self._size

def map_input_to_action(keys, mouse_buttons, mouse_pos, player):
    """Maps human keyboard/mouse input to the environment's discrete action space."""
    # Attack action (1=LMB) has priority
    if mouse_buttons[0]:
        dx = mouse_pos[0] - player.middle[0]
        dy = mouse_pos[1] - player.middle[1]

        # atan2 gives angle in radians, convert to degrees. Y is inverted for pygame.
        angle = math.degrees(math.atan2(-dy, dx))

        # Map angle to one of 8 attack directions (actions 9-16)
        if -22.5 <= angle < 22.5:   return 11 # Right
        if 22.5 <= angle < 67.5:    return 12 # Down-Right
        if 67.5 <= angle < 112.5:   return 13 # Down
        if 112.5 <= angle < 157.5:  return 14 # Down-Left
        if 157.5 <= angle or angle < -157.5: return 15 # Left
        if -157.5 <= angle < -112.5: return 16 # Up-Left
        if -112.5 <= angle < -67.5: return 9  # Up
        if -67.5 <= angle < -22.5:  return 10 # Up-Right

    # Movement actions (1-8)
    up = keys[pygame.K_w]
    down = keys[pygame.K_s]
    left = keys[pygame.K_a]
    right = keys[pygame.K_d]

    # Diagonal movement
    if up and left: return 8 # Up-Left
    if up and right: return 2 # Up-Right
    if down and left: return 6 # Down-Left
    if down and right: return 4 # Down-Right

    # Cardinal movement
    if up: return 1 # Up
    if down: return 5 # Down
    if left: return 7 # Left
    if right: return 3 # Right

    # No input
    return 0 # Idle

def rotate_image(source_pos, target_pos, image):
    # ... (copy the function from your old game file) ...
    source_pos_vector = pygame.math.Vector2(source_pos)
    target_pos_vector = pygame.math.Vector2(target_pos)
    direction = target_pos_vector - source_pos_vector
    angle = math.degrees(math.atan2(-direction.y, direction.x))
    rotated_image = pygame.transform.rotate(image, angle)
    new_rect = rotated_image.get_rect(center=image.get_rect(center=source_pos).center)
    return rotated_image

def snap_rotate_image(source_pos, target_pos, image):
    # ... (copy the function from your old game file) ...
    source_pos_vector = pygame.math.Vector2(source_pos)
    target_pos_vector = pygame.math.Vector2(target_pos)
    direction = target_pos_vector - source_pos_vector
    angle = math.degrees(math.atan2(-direction.y, direction.x))
    snapped_angle = round(angle / 45) * 45
    rotated_image = pygame.transform.rotate(image, snapped_angle)
    return rotated_image

# ---------- Gymnasium Environment Wrapper ----------

class KnightsFuryEnv(gym.Env):
    """
    Gymnasium environment for Knight's Fury.
    This class encapsulates the core game logic, making it independent of the GUI.
    """
    metadata = {"render_modes": ["human", "headless"], "render_fps": 60}

    def __init__(self, render_mode="headless", ui_elements=None):
        super().__init__()
        assert render_mode in self.metadata["render_modes"]
        self.render_mode = render_mode

        # UI elements are passed for rendering in human mode
        self.ui = ui_elements if ui_elements else {}

        # --- Action and Observation Spaces ---
        # 0=Idle, 1-8=Move, 9-16=Attack
        self.action_space = spaces.Discrete(17)
        # Obs: [player_x, player_y, player_hp, enemy_x, enemy_y, enemy_hp, dx, dy, dist, wave] (normalized)
        self.observation_space = spaces.Box(low=0.0, high=1.0, shape=(10,), dtype=np.float32)

        # --- Game State ---
        self.field = Field()
        self.player = Player(self.field)
        self.enemies = []
        self.wave = 0
        self.score = 0
        self.start_time = time.time()
        self.player_attack_cooldown = 500  # ms
        self.last_player_attack = 0

        # --- Rendering and Collision Surfaces ---
        self.screen = None
        self.clock = None
        self._collision_surface = None
        if self.render_mode == "human":
            # If rendering, use the main screen passed via ui_elements
            self.screen = self.ui.get("screen")
            self.clock = pygame.time.Clock()
            self._collision_surface = self.screen
        else:
            # For headless mode, create a dummy surface for collision checks
            self._collision_surface = pygame.Surface(self.field.size)

    def _get_obs(self):
        f_len = self.field.sidelength
        px_norm = self.player.x / f_len
        py_norm = self.player.y / f_len
        php_norm = self.player.health / getattr(self.player, 'max_health', 1)

        # Use the closest enemy for the observation
        closest_enemy = self._get_closest_enemy()
        if closest_enemy:
            ex_norm = closest_enemy.x / f_len
            ey_norm = closest_enemy.y / f_len
            ehp_norm = closest_enemy.health / getattr(closest_enemy, 'max_health', 1)
            dx = ex_norm - px_norm
            dy = ey_norm - py_norm
            dist = math.hypot(dx, dy)
        else:
            ex_norm, ey_norm, ehp_norm, dx, dy, dist = 0.0, 0.0, 0.0, 0.0, 0.0, 0.0

        return np.array([
            px_norm, py_norm, php_norm,
            ex_norm, ey_norm, ehp_norm,
            dx, dy, dist,
            self.wave / 10.0 # Normalize wave number assuming it won't exceed 10 in a typical run
        ], dtype=np.float32)

    def _get_closest_enemy(self):
        if not self.enemies:
            return None
        return min(self.enemies, key=lambda e: math.hypot(e.x - self.player.x, e.y - self.player.y))

    def _spawn_wave(self):
        self.wave += 1
        enemy_count = 1 + self.wave # Simple scaling
        self.enemies = [SmallGoblin(self.field) for _ in range(enemy_count)]

        # Set max_health for normalization
        if not hasattr(self.player, 'max_health'): self.player.max_health = self.player.health
        for e in self.enemies:
            if not hasattr(e, 'max_health'): e.max_health = e.health

        print(f"Wave {self.wave} started with {len(self.enemies)} enemies.")


    def reset(self, *, seed=None, options=None):
        super().reset(seed=seed)
        self.field = Field()
        self.player = Player(self.field)
        self.player.max_health = 1 # Set initial max health
        self.wave = 0
        self.score = 0
        self.start_time = time.time()
        self.last_player_attack = 0

        self._spawn_wave()

        return self._get_obs(), {}

    def step(self, action):
        reward = -0.01 # Small penalty for each step to encourage action
        terminated = False
        truncated = False # Not used, but part of the API

        # --- Action Handling ---
        # 1-8: Movement
        if 1 <= action <= 8:
            dirs = [(0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1)]
            dx, dy = dirs[action - 1]
            length = math.hypot(dx, dy)
            if length > 0:
                dx /= length
                dy /= length
            self.player.x = np.clip(self.player.x + dx * self.player.movespeed, 0, self.field.sidelength - self.player.size[0])
            self.player.y = np.clip(self.player.y + dy * self.player.movespeed, 0, self.field.sidelength - self.player.size[1])
            self.player.rect.topleft = (self.player.x, self.player.y)
            self.player.middle = (self.player.x + self.player.size[0]/2, self.player.y + self.player.size[1]/2)
            self.player.position = (self.player.x, self.player.y)

        # 9-16: Attack
        elif 9 <= action <= 16:
            current_time = int(time.time() * 1000)
            if current_time - self.last_player_attack >= self.player_attack_cooldown:
                self.last_player_attack = current_time
                dirs = [(0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1)]
                dx, dy = dirs[action - 9]

                # Calculate target position for headless hit check
                target_x = self.player.middle[0] + dx * self.player.sword_size
                target_y = self.player.middle[1] + dy * self.player.sword_size

                hit_indices = self.player.check_hit_headless(self._collision_surface, self.enemies, (target_x, target_y))

                for idx in hit_indices:
                    if idx < len(self.enemies):
                        self.enemies[idx].health -= 1
                        reward += 0.5 # Reward for hitting an enemy

        # --- Update Game World ---
        # Update enemies (movement, attacking player)
        for enemy in self.enemies:
            enemy.update(self.player.position, self.player.rect, enemy.speed, self.enemies)
            if enemy.hitplayer:
                self.player.health -= 1
                reward -= 1.0 # Penalty for getting hit
                enemy.hitplayer = False

        # Remove dead enemies
        dead_enemies = [e for e in self.enemies if e.health <= 0]
        if dead_enemies:
            reward += 2.0 * len(dead_enemies) # Reward for each kill
            self.player.kills += len(dead_enemies)
            self.score = self.player.kills * self.wave
            self.enemies = [e for e in self.enemies if e.health > 0]

        # --- Check for End Conditions ---
        if self.player.health <= 0:
            terminated = True
            reward = -10.0 # Large penalty for dying

        # --- Wave Progression ---
        if not self.enemies and not terminated:
            reward += 10.0 # Large reward for clearing a wave
            self._spawn_wave()

        obs = self._get_obs()
        return obs, reward, terminated, truncated, {}

    def render(self):
        if self.render_mode != "human":
            return

        # --- Drawing Logic (only in human mode) ---
        self.field.draw(self.screen) # This should draw the background texture

        # Draw enemies with their textures
        for enemy in self.enemies:
            # This is a simplified version. You'll need to adapt it
            # if different enemies have different images.
            # Let's assume a mapping exists or use a default.
            if isinstance(enemy, Ogre): img = ogre_img
            elif isinstance(enemy, Orc): img = orc_img
            elif isinstance(enemy, archer): img = archer_img
            else: img = enemy_goblin_img # Default

            # Rotate the enemy image to the player position
            scaled_img = pygame.transform.scale(img, enemy.size)
            rotated_img = rotate_image(enemy.middle, self.player.middle, scaled_img)
            self.screen.blit(rotated_img, enemy.rect.topleft)

        # Draw player with texture
        # Note: Player animation logic (moving vs still) needs to be tracked in the env
        # For now, let's just draw the still sprite.
        rotated_player_img = snap_rotate_image(self.player.middle, pygame.mouse.get_pos(), knight_still_sprite)
        self.screen.blit(rotated_player_img, self.player.rect.topleft)

        # Manual attacking still needs to be handled for human mode
        # This is a bit tricky since the `step` function now drives attacks.
        # We can add a simple visual effect for attacking.
        if self.player.attacking: # You'll need to add this flag to the player
            # Draw a simple attack flash or effect
            pygame.draw.circle(self.screen, (255, 255, 0), self.player.middle, self.player.sword_size, 3)

        # Draw UI
        if self.ui.get("sidemenu"):
            elapsed_time = int(time.time() - self.start_time)
            self.ui["sidemenu"].draw(self.screen)
            self.ui["sidemenu"].draw_info(self.screen, self.player.health, self.player.kills, elapsed_time,
                                          self.player.arrowcount, self.wave, self.score, GAME_STATE["highscore"])

        if self.ui.get("cursor"):
            self.ui["cursor"].draw(self.screen)

        pygame.display.flip()
        self.clock.tick(self.metadata["render_fps"])

    def close(self):
        # In this integrated model, pygame.quit() is handled by the main script
        pass


# ---------- Main Game Execution Block ----------
if __name__ == "__main__":

    # --- Initialization ---
    screen = None
    ui_elements = {}

    # This part is fine
    if GUI_ENABLED:
        pygame.init()
        pygame.mixer.init()
        screen_width, screen_height = 1280, 720
        screen = pygame.display.set_mode((screen_width, screen_height), pygame.RESIZABLE)
        pygame.display.set_caption("Knight's Fury")
        pygame.display.set_icon(game_icon)
        pygame.mouse.set_visible(False)
        start_screen = Start_Screen(screen_width, screen_height)
        main_menu = MainMenu(screen_width, screen_height)
        options = Options(screen, screen_width, screen_height)
        death_screen = Death_Screen(screen, None, None)
        sidemenu = SideMenu(screen_width, screen_height)
        cursor = Cursor()
        snowflakes = [{'x': random.randint(0, screen_width), 'y': random.randint(0, screen_height), 'size': random.randint(1, 3), 'speed': random.randint(1, 3)} for _ in range(100)]
        ui_elements = {"screen": screen, "sidemenu": sidemenu, "cursor": cursor}

    # --- Environment Setup ---
    render_mode = "human" if GUI_ENABLED else "headless"
    env = KnightsFuryEnv(render_mode=render_mode, ui_elements=ui_elements)

    # --- Agent Model Loading (Clearer Logic) ---
    if PPO and GAME_STATE["agent_mode"]: # Only try to load if agent mode is on

        PROJECT_ROOT_PATH = os.path.abspath(os.path.join(GAME_PATH, '..'))

        model_path = os.path.join(PROJECT_ROOT_PATH, "stable_baseline", "model_to_be_loaded.zip")
        print(f"Attempting to load agent model from: {model_path}")
        if os.path.exists(model_path):
            try:
                GAME_STATE["agent_model"] = PPO.load(model_path, env=env)
                print("Agent model loaded successfully.")
            except Exception as e:
                print(f"!!! CRITICAL: Failed to load agent model. Error: {e}")
                GAME_STATE["agent_model"] = None # Ensure it's None on failure
        else:
            print(f"!!! CRITICAL: Agent model file not found at path.")
            GAME_STATE["agent_model"] = None

    # --- Highscore Loading ---
    try:
        with open(get_path("_resources", "highscore.txt"), "r") as f:
            GAME_STATE["highscore"] = max(int(line.strip()) for line in f if line.strip().isdigit())
    except (IOError, ValueError):
        GAME_STATE["highscore"] = 0

    # --- Main Loop Setup ---
    obs, info = env.reset()
    run = True

    # --- Final Pre-Loop Sanity Check ---
    if not GUI_ENABLED:
        # If GUI is off, we MUST be in agent mode and the model MUST be loaded.
        print("Headless mode detected. Forcing 'running' state.")
        GAME_STATE["status"] = "running"

        if not GAME_STATE["agent_model"]:
            # This is the final gatekeeper.
            print("ERROR: Agent model is not available for headless execution. Exiting.")
            run = False
        else:
            print("Agent model is available. Starting headless run.")

    # --- Main Game Loop ---
    while run:
        # --- Event Handling (only matters in GUI mode) ---
        if GUI_ENABLED:
            events = pygame.event.get()
            for event in events:
                if event.type == pygame.QUIT:
                    run = False
                if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                    GAME_STATE["status"] = "mainmenu"

                # --- Menu Navigation ---
                if event.type == pygame.MOUSEBUTTONDOWN:
                    mouse_pos = event.pos
                    if GAME_STATE["status"] == "start_screen" and start_screen.rect.collidepoint(mouse_pos):
                        GAME_STATE["status"] = "mainmenu"

                    elif GAME_STATE["status"] == "mainmenu":
                        if main_menu.start_rect.collidepoint(mouse_pos):
                            obs, info = env.reset()
                            GAME_STATE["status"] = "running"
                        elif main_menu.options_rect.collidepoint(mouse_pos):
                            GAME_STATE["status"] = "options"
                        elif main_menu.quit_rect.collidepoint(mouse_pos):
                            run = False

                    elif GAME_STATE["status"] == "options":
                        # Add a new button rect to the Options class for this to work
                        if not hasattr(options, 'agent_button'):
                            options.agent_button = pygame.Rect(options.music_button.left, options.music_button.bottom + 20, options.music_button.width, options.music_button.height)

                        if options.back_button.collidepoint(mouse_pos):
                            GAME_STATE["status"] = "mainmenu"
                        elif options.agent_button.collidepoint(mouse_pos):
                            GAME_STATE["agent_mode"] = not GAME_STATE["agent_mode"]
                            print(f"Agent mode toggled: {'ON' if GAME_STATE['agent_mode'] else 'OFF'}")

                    elif GAME_STATE["status"] == "death_screen":
                        if death_screen.restart_button.collidepoint(mouse_pos):
                            obs, info = env.reset()
                            GAME_STATE["status"] = "running"
                        elif death_screen.main_menu_button.collidepoint(mouse_pos):
                            GAME_STATE["status"] = "mainmenu"
                        elif death_screen.quit_button.collidepoint(mouse_pos):
                            run = False

        # --- Game State Machine ---
        if GAME_STATE["status"] == "running":
            action = 0  # Default to idle
            if GAME_STATE["agent_mode"] and GAME_STATE["agent_model"]:
                action, _ = GAME_STATE["agent_model"].predict(obs, deterministic=True)
            elif GUI_ENABLED:
                keys = pygame.key.get_pressed()
                mouse_buttons = pygame.mouse.get_pressed()
                mouse_pos = pygame.mouse.get_pos()
                action = map_input_to_action(keys, mouse_buttons, mouse_pos, env.player)

            obs, reward, terminated, truncated, info = env.step(int(action))

            if terminated:
                print(f"Run ended. Final Score: {env.score}")
                if env.score > GAME_STATE["highscore"]:
                    GAME_STATE["highscore"] = env.score
                    try:
                        with open(get_path("_resources", "highscore.txt"), "a") as f:
                            f.write(str(env.score) + "\n")
                    except IOError:
                        print("Could not save highscore.")

                if GUI_ENABLED:
                    death_screen.player = env.player # Update with final player state
                    death_screen.field = env.field
                    GAME_STATE["status"] = "death_screen"
                else:
                    run = False

            if GUI_ENABLED:
                env.render()

        elif GUI_ENABLED: # Handle drawing of menus
            if GAME_STATE["status"] == "start_screen":
                start_screen.draw(screen, snowflakes, 0, pygame.time.get_ticks())
                cursor.draw(screen)
            elif GAME_STATE["status"] == "mainmenu":
                main_menu.draw(screen, pygame.time.get_ticks(), 0)
                cursor.draw(screen)
            elif GAME_STATE["status"] == "options":
                options.draw(screen, snowflakes) # Draw the base options screen first

                # =================================================================
                # === ADD THIS BLOCK TO CREATE THE BUTTON BEFORE USING IT ===

                # Check if the button has been created. If not, create it.
                # This ensures it's only created once.
                if not hasattr(options, 'agent_button'):
                    # Position the new button below the music_button
                    # This assumes options.music_button exists from your old code.
                    # If not, use options.back_button as a reference.
                    ref_button = options.music_button if hasattr(options, 'music_button') else options.back_button
                    options.agent_button = pygame.Rect(
                        ref_button.left,
                        ref_button.bottom + 20, # 20 pixels below the reference button
                        ref_button.width,
                        ref_button.height
                    )
                # =================================================================

                # Draw the new Agent Mode button background (optional, for visual consistency)
                # You might need to adjust the color or use an image
                screen.blit(options.button_texture, options.agent_button.topleft)

                # Draw the new Agent Mode button text
                # We need to ensure the font exists. Let's borrow it from the options object.
                font_to_use = options.font if hasattr(options, 'font') else pygame.font.Font(None, 40)
                agent_text = f"Agent Mode: {'ON' if GAME_STATE['agent_mode'] else 'OFF'}"
                text_surf = font_to_use.render(agent_text, True, (255, 255, 255))
                text_rect = text_surf.get_rect(center=options.agent_button.center)
                screen.blit(text_surf, text_rect)

                cursor.draw(screen)
            elif GAME_STATE["status"] == "death_screen":
                death_screen.draw(env.enemies)
                cursor.draw(screen)

            pygame.display.flip()
            pygame.time.Clock().tick(60)

    # --- Cleanup ---
    env.close()
    if GUI_ENABLED:
        pygame.quit()

    print("Game Closed.")