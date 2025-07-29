# --- Knights_Fury/code/game_headless.py ---

# ---------- Import Modules and Libraries ----------
import gymnasium as gym
from gymnasium import spaces
import numpy as np
import pygame
import json
import random
import math
import time
import sys
import os

os.environ['TF_ENABLE_ONEDNN_OPTS'] = '0' # This disables the oneDNN optimizations for tensorflow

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
DEBUG_MODE = False

# Game state dictionary to manage modes and the agent model
GAME_STATE = {
    "agent_mode": False,
    "agent_model": None,
    "status": "start_screen", # "start_screen", "mainmenu", "options", "running", "death_screen",
    "highscore": 0
}

# ---------- Helper Classes and Functions ----------

class DummyScreen:
    """A minimal screen-like object for providing a size for headless collision checks."""
    def __init__(self, size):
        self._size = size

    def get_size(self):
        return self._size

def play_music(track_to_play, force_restart = False):
    """
    Plays a music track, optionally restarting it if already playing.
    """
    global current_music

    if current_music == track_to_play and not force_restart:
        return

    # Otherwise, load the new track, play it, and update our tracker
    pygame.mixer.music.load(track_to_play)
    pygame.mixer.music.play(-1) # -1 means loop indefinitely
    current_music = track_to_play

def map_input_to_action(keys, mouse_buttons, mouse_pos, player):
    """Maps human keyboard/mouse input to the environment's discrete action space."""
    # Attack action (1=LMB) has priority
    if mouse_buttons[0]:
        dx = mouse_pos[0] - player.middle[0]
        dy = mouse_pos[1] - player.middle[1]

        # atan2 gives angle in radians, convert to degrees.
        angle = math.degrees(math.atan2(dy, dx))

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

def draw_rotated_image(screen, image, position, angle):
    """Rotates an image and blits it to the screen, centered on a given position."""
    # Rotate the original image without changing its size.
    rotated_image = pygame.transform.rotate(image, angle)
    # Get a new rectangle and set its center to the specified position.
    new_rect = rotated_image.get_rect(center=position)
    # Blit the rotated image to the screen using the new rect's top-left.
    screen.blit(rotated_image, new_rect.topleft)

def load_config():
    """Loads values from config.json."""
    try:
        config_path = os.path.join(CODE_PATH, 'config.json')
        with open(config_path, 'r') as f:
            config = json.load(f)
        print("Config-file loaded successfully from config.json.")
        return config['player_params']
    except (FileNotFoundError, KeyError) as e:
        print(f"!!! WARNING: Could not load config.json or 'player' key missing. Using default player. Error: {e}")
        # Define default rewards as a fallback
        return {
            "player_attack_cooldown": 500
        }

config = load_config()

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

        # --- Load Resources ---
        self.rewards = self._load_reward_config()

        # --- Game State ---
        self.field = Field()
        self.player = Player(self.field)
        self.current_reward = 0
        self.last_player_attack = 0
        self.player_is_attacking = False
        self.player_attack_frame = 0
        self.attack_animation_speed = 60 # ms per frame
        self.last_attack_frame_time = 0
        self.last_player_direction = (1, 0) # Default to looking right
        self.initial_enemy_count = 3
        self.enemies = []
        self.enemycount = self.initial_enemy_count
        self.wave = 0
        self.score = 0
        self.start_time = time.time()
        self.player_attack_cooldown = ((config['player_attack_cooldown']) / 1000) * 60 # Convert ms to frames (assuming 60 FPS)
        self.last_player_attack = 0
        self.last_player_attack_step = 0
        self.episode_step_counter = 0
        self.player_active_hitbox_corners = None
        self.enemy_active_hitboxes = [] # A list of {'corners':[], 'lifetime':_} dicts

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

    def _load_reward_config(self):
        """Loads reward values from config.json."""
        try:
            # The config.json is in the same directory as this script.
            # CODE_PATH is globally defined at the top of the file.
            config_path = os.path.join(CODE_PATH, 'config.json')
            with open(config_path, 'r') as f:
                config = json.load(f)
            print("Reward configuration loaded successfully from config.json.")
            return config['rewards']
        except (FileNotFoundError, KeyError) as e:
            print(f"!!! WARNING: Could not load config.json or 'rewards' key missing. Using default rewards. Error: {e}")
            # Define default rewards as a fallback
            return {
                "on_kill_enemy": 2.0,
                "on_hit_enemy": 0.5,
                "on_player_death": -10.0,
                "on_clear_wave": 10.0,
                "on_get_hit": -1.0,
                "per_step_penalty": -0.01
            }

    def _get_attack_target_pos(self, action):
        """Calculates the precise target position for hit detection based on an action."""
        if not (9 <= action <= 16):
            # If not an attack action, return a default position (e.g., in front of player)
            return (self.player.middle[0] + self.last_player_direction[0] * self.player.sword_size,
                    self.player.middle[1] + self.last_player_direction[1] * self.player.sword_size)

        dirs = [(0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1)]
        dx, dy = dirs[action - 9]

        target_x = self.player.middle[0] + dx * self.player.sword_size
        target_y = self.player.middle[1] + dy * self.player.sword_size
        return (target_x, target_y)

    def _get_obs(self):
        """
        Generates the observation for the current state of the environment.
        """
        f_len = self.field.sidelength
        px_norm = self.player.x / f_len                                                 # player x normalized
        py_norm = self.player.y / f_len                                                 # player y normalized
        php_norm = self.player.health / getattr(self.player, 'max_health', 1)           # player health normalized

        # Use the closest enemy for the observation
        closest_enemy = self._get_closest_enemy()
        if closest_enemy:
            ex_norm = closest_enemy.x / f_len                                           # enemy x normalized
            ey_norm = closest_enemy.y / f_len                                           # enemy y normalized
            ehp_norm = closest_enemy.health / getattr(closest_enemy, 'max_health', 1)   # enemy health normalized
            dx = ex_norm - px_norm                                                      # distance x normalized
            dy = ey_norm - py_norm                                                      # distance y normalized
            dist = math.hypot(dx, dy)                                       # Euclidean distance
        else:
            ex_norm, ey_norm, ehp_norm, dx, dy, dist = 0.0, 0.0, 0.0, 0.0, 0.0, 0.0

        return np.array([
            px_norm, py_norm, php_norm,
            ex_norm, ey_norm, ehp_norm,
            dx, dy, dist,
            self.wave / 10.0                                                            # Normalize wave number assuming it won't exceed 10 in a typical run
        ], dtype=np.float32)

    def _get_closest_enemy(self):
        """
        Finds the closest enemy to the player based on Euclidean distance.
        """
        if not self.enemies:
            return None
        return min(self.enemies, key=lambda e: math.hypot(e.x - self.player.x, e.y - self.player.y))

    def _spawn_wave(self):
        """
        Spawns a new wave of enemies based on the requested logic.
        """
        self.wave += 1
        if DEBUG_MODE:
            print(f"--- Starting Wave {self.wave} ---")

        new_enemies = []

        # Wave 1 (which corresponds to your logic's "wave 0") is a special case
        if self.wave == 1:
            new_enemies = [SmallGoblin(self.field) for _ in range(self.initial_enemy_count)]
        else:
            # For subsequent waves, calculate Goblins and Orcs
            num_goblins = round((self.enemycount / 2) * self.wave)
            num_orcs = self.wave - 1
            new_enemies.extend([SmallGoblin(self.field) for _ in range(num_goblins)])
            new_enemies.extend([Orc(self.field) for _ in range(num_orcs)])

            # Add a single Ogre specifically on every 3rd wave
            if self.wave > 3:
                new_enemies.append(Ogre(self.field))

            # Add a number of Ogres every 5th wave
            if self.wave > 1 and self.wave % 5 == 0:
                num_ogres = round(self.wave / 2)
                new_enemies.extend([Ogre(self.field) for _ in range(num_ogres)])

            """ Maybe add Archers in the future; for now only melee enemies (whole env needs rework for ranged enemies)
            # Add Archers from wave 4 onwards (your logic's "wave > 3")
            if self.wave > 3:
                num_archers = round(self.wave / 2)
                new_enemies.extend([archer(self.field) for _ in range(num_archers)])
            """

        # Redid player health increase, compared to old game logic.
        if self.wave % 3 == 0 and self.wave > 1:
            self.player.health += 1
            self.player.max_health += 1

        # Assign the newly created enemies to the environment
        self.enemies = new_enemies

        # Set max_health for all new enemies for observation normalization
        for e in self.enemies:
            if not hasattr(e, 'max_health'):
                e.max_health = e.health

        self.enemycount += 1
        if DEBUG_MODE:
            print(f"Spawned {len(self.enemies)} enemies.")

    def reset(self, *, seed=None, options=None):
        super().reset(seed=seed)
        self.field = Field()
        self.player = Player(self.field)
        self.player.max_health = 1                  # Set initial max health
        self.wave = 0
        self.score = 0
        self.start_time = time.time()
        self.last_player_attack = 0
        self.last_player_attack_step = 0
        self.episode_step_counter = 0
        self.enemycount = self.initial_enemy_count

        # Reset animation state
        self.player_is_attacking = False
        self.player_attack_frame = 0
        self.last_player_direction = (1, 0)
        self.player_active_hitbox_corners = None    # Reset player hitbox corners
        self.enemy_active_hitboxes = []             # Reset enemy hitboxes

        self.current_reward = 0.0                   # Reset the current reward for a new episode

        self._spawn_wave()

        return self._get_obs(), {}

    def step(self, action):
        self.episode_step_counter += 1
        step_reward = 0.0

        step_reward += self.rewards['per_step_penalty']  # Small penalty for each step taken
        terminated = False
        truncated = False # Not used, but part of the API

        # --- Action Handling ---
        # 1-8: Movement Actions Block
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

        # 9-16: Attack Actions Block
        elif 9 <= action <= 16:
            """ DEPRECATED: Old time-based cooldown logic
            current_time = int(time.time() * 1000)
            if current_time - self.last_player_attack >= self.player_attack_cooldown:
            """
            if self.episode_step_counter - self.last_player_attack_step >= self.player_attack_cooldown:
                #self.last_player_attack = current_time # DEPRECATED: Old time-based cooldown logic
                self.last_player_attack_step = self.episode_step_counter
                self.player_is_attacking = True
                self.player_attack_frame = 0
                self.last_attack_frame_time = pygame.time.get_ticks()

                dirs = [(0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1)]
                dx, dy = dirs[action - 9]
                self.last_player_direction = (dx, dy)

                # --- CREATE AND STORE THE HITBOX HERE ---
                target_pos = self._get_attack_target_pos(action)
                hitbox_width = self.player.size[0] * 3
                hitbox_height = self.player.size[1]

                # Create the definitive corners for this attack
                self.player_active_hitbox_corners = self.player.calculate_corners(target_pos, hitbox_width, hitbox_height)

                # Use a temporary surface and the stored corners for the actual check
                attack_polygon_shape = pygame.draw.polygon(self._collision_surface, (0,0,0), self.player_active_hitbox_corners)

                hit_indices = []
                for idx, enemy in enumerate(self.enemies):
                    if attack_polygon_shape.colliderect(enemy.rect):
                        hit_indices.append(idx)
                if hit_indices:
                    if DEBUG_MODE:
                        print(f"Player hit {len(hit_indices)} enemies in wave {self.wave}.")
                    if GUI_ENABLED and self.render_mode != "headless":
                        random.choice(player_sword_hit).play()
                for idx in hit_indices:
                    if idx < len(self.enemies):
                        self.enemies[idx].health -= 1
                        step_reward += self.rewards['on_hit_enemy'] # Reward for hitting an enemy

            else:
                # If no attach action, no active hitbox
                if not self.player_is_attacking:
                    self.player_active_hitbox_corners = None

        # --- Update Game World ---
        # Update enemies (movement, attacking player)
        for enemy in self.enemies:
            is_attacking_now = enemy.is_attacking and (self.episode_step_counter - enemy.last_attack_step >= enemy.delay)

            enemy.update(self.player.position, self.player.rect, enemy.speed, self.enemies, self.episode_step_counter)

            if is_attacking_now and enemy.type == "melee":
                hitbox_rect = pygame.Rect(0, 0, enemy.weaponsize, enemy.weaponsize)
                hitbox_rect.center = enemy.middle
                # Add to our list with a lifetime so it disappears
                self.enemy_active_hitboxes.append({
                    'rect': hitbox_rect,
                    'lifetime': pygame.time.get_ticks() + 200 # Visible for 200ms
                })

            if enemy.hitplayer:
                if GUI_ENABLED and self.render_mode != "headless":
                    random.choice(player_damage).play()
                self.player.health -= 1
                step_reward += self.rewards['on_get_hit'] # Penalty for getting hit
                enemy.hitplayer = False

        # Remove dead enemies
        dead_enemies = [e for e in self.enemies if e.health <= 0]
        if dead_enemies:
            step_reward += self.rewards['on_kill_enemy'] * len(dead_enemies) # Reward for each kill
            self.player.kills += len(dead_enemies)
            self.score = self.player.kills * self.wave
            self.enemies = [e for e in self.enemies if e.health > 0]

        # --- Check for End Conditions ---
        if self.player.health <= 0:
            terminated = True
            step_reward += self.rewards['on_player_death'] # Large penalty for dying

        # --- Wave Progression ---
        if not self.enemies and not terminated:
            step_reward += self.rewards['on_clear_wave'] # Large reward for clearing a wave
            self._spawn_wave()

        obs = self._get_obs()

        self.current_reward += step_reward

        return obs, step_reward, terminated, truncated, {}

    def render(self):
        if self.render_mode != "human":
            return

        # --- Define Target Position ONCE ---
        # This block ensures 'target_pos' is always defined before it's used.
        if GAME_STATE["agent_mode"]:
            # Agent's target is based on its last action direction
            target_x = self.player.middle[0] + self.last_player_direction[0]
            target_y = self.player.middle[1] + self.last_player_direction[1]
            target_pos = (target_x, target_y)
        else:
            # Human player's target is the mouse
            target_pos = pygame.mouse.get_pos()

        # --- Calculate angle based on the unified target_pos ---
        # We need this angle for both the attack animation and the player sprite.
        direction_vec = pygame.math.Vector2(target_pos) - pygame.math.Vector2(self.player.middle)
        # Check if the vector has a length to avoid division by zero
        if direction_vec.length() > 0:
            angle = direction_vec.angle_to((1, 0)) # Angle to the horizontal axis
        else:
            angle = 0 # Default angle if target is same as player center

        snapped_angle = round(-angle / 45) * 45 # Use negative angle for pygame's coordinate system

        # --- Drawing Logic ---
        self.field.draw(self.screen)

        # Draw Enemies (this part was okay)
        for enemy in self.enemies:
            if isinstance(enemy, Ogre): img = ogre_img
            elif isinstance(enemy, Orc): img = orc_img
            elif isinstance(enemy, archer): img = archer_img
            else: img = enemy_goblin_img
            scaled_img = pygame.transform.scale(img, enemy.size)

            enemy_dx = self.player.middle[0] - enemy.middle[0]
            enemy_dy = self.player.middle[1] - enemy.middle[1]
            enemy_angle = math.degrees(math.atan2(-enemy_dy, enemy_dx))
            draw_rotated_image(self.screen, scaled_img, enemy.rect.center, enemy_angle)

        if DEBUG_MODE:
            current_time = pygame.time.get_ticks()
            self.enemy_active_hitboxes = [
                hb for hb in self.enemy_active_hitboxes if current_time < hb['lifetime']
            ]

            for hitbox_info in self.enemy_active_hitboxes:
                s = pygame.Surface(self.screen.get_size(), pygame.SRCALPHA)
                pygame.draw.rect(s, (0, 255, 255, 100), hitbox_info['rect']) # Cyan
                self.screen.blit(s, (0,0))

        # Draw Player Attack Animation (if happening)
        if self.player_is_attacking:
            # Update frame
            if pygame.time.get_ticks() - self.last_attack_frame_time > self.attack_animation_speed:
                self.player_attack_frame += 1
                self.last_attack_frame_time = pygame.time.get_ticks()
                if self.player_attack_frame >= len(sword_sprites):
                    self.player_is_attacking = False
                    self.player_attack_frame = 0

            if self.player_is_attacking:
                sword_image = sword_sprites[self.player_attack_frame]
                draw_rotated_image(self.screen, sword_image, self.player.rect.center, -snapped_angle - 90)

                if DEBUG_MODE and self.player_active_hitbox_corners is not None:
                    s = pygame.Surface(self.screen.get_size(), pygame.SRCALPHA)
                    pygame.draw.polygon(s, (255, 0, 0, 128), self.player_active_hitbox_corners)
                    self.screen.blit(s, (0,0))


        # Draw Player Sprite
        player_image_to_draw = knight_still_sprite
        draw_rotated_image(self.screen, player_image_to_draw, self.player.rect.center, -snapped_angle)

        # --- Draw UI ---
        if self.ui.get("sidemenu"):
            elapsed_time = int(time.time() - self.start_time)
            self.ui["sidemenu"].draw(self.screen)

            agent_mode_enabled = GAME_STATE["agent_mode"]
            self.ui["sidemenu"].draw_info(agent_mode_enabled , self.screen, self.player.health, self.player.kills, elapsed_time,
                                          self.player.arrowcount, self.wave, self.score, GAME_STATE["highscore"], self.current_reward)

        if self.ui.get("cursor"):
            # Hide the system cursor and draw the custom one
            pygame.mouse.set_visible(False)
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
        options = Options(screen, screen_width, screen_height, agent_mode=GAME_STATE["agent_mode"], debug_mode = DEBUG_MODE)
        death_screen = Death_Screen(screen, None, None)
        sidemenu = SideMenu(screen_width, screen_height)
        cursor = Cursor()
        snowflakes = [{'x': random.randint(0, screen_width), 'y': random.randint(0, screen_height), 'size': random.randint(1, 3), 'speed': random.randint(1, 3)} for _ in range(100)]
        ui_elements = {"screen": screen, "sidemenu": sidemenu, "cursor": cursor}

    # --- Environment Setup ---
    render_mode = "human" if GUI_ENABLED else "headless"
    env = KnightsFuryEnv(render_mode=render_mode, ui_elements=ui_elements)

    # --- Agent Model Loading ---
    if PPO:
        PROJECT_ROOT_PATH = os.path.abspath(os.path.join(GAME_PATH, '..'))
        model_path = os.path.join(PROJECT_ROOT_PATH, "stable_baseline", "model_to_be_loaded.zip")

        print(f"Attempting to load agent model from: {model_path}")
        if os.path.exists(model_path):
            try:
                # Load the model and store it in the game state.
                GAME_STATE["agent_model"] = PPO.load(model_path, env=env)
                print("Agent model loaded successfully.")
            except Exception as e:
                print(f"!!! CRITICAL: Failed to load agent model. Error: {e}")
                GAME_STATE["agent_model"] = None # Ensure it's None on failure
        else:
            print(f"!!! CRITICAL: Agent model file not found at path.")
            GAME_STATE["agent_model"] = None

    # --- Music and Sound Setup ---
    INTRO_MUSIC = get_path("_sounds", "ominous-soundscape-for-intense-moments-158460.mp3")
    MENU_MUSIC = get_path("_sounds", "Minifantasy_Dungeon_Music", "Music", "Goblins_Den_(Regular).wav")
    BATTLE_MUSIC = get_path("_sounds", "Minifantasy_Dungeon_Music", "Music", "Goblins_Dance_(Battle).wav")
    current_music = MENU_MUSIC

    # --- Highscore Loading ---
    try:
        with open(get_path("_resources", "highscore.txt"), "r") as f:
            GAME_STATE["highscore"] = max(int(line.strip()) for line in f if line.strip().isdigit())
    except (IOError, ValueError):
        GAME_STATE["highscore"] = 0

    # --- Main Loop Setup ---
    obs, info = env.reset()
    run = True
    start_screen_timer_start = pygame.time.get_ticks() if GUI_ENABLED else 0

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
                            play_music(BATTLE_MUSIC, force_restart=True) # Restart battle music
                        elif main_menu.options_rect.collidepoint(mouse_pos):
                            GAME_STATE["status"] = "options"
                        elif main_menu.quit_rect.collidepoint(mouse_pos):
                            run = False

                    elif GAME_STATE["status"] == "options":
                        if options.back_button.collidepoint(mouse_pos):
                            GAME_STATE["status"] = "mainmenu"
                        elif options.music_button.collidepoint(mouse_pos):
                            if pygame.mixer.music.get_volume() > 0:
                                pygame.mixer.music.set_volume(0)
                                options.music_button_text = "Music: Off"
                            else:
                                pygame.mixer.music.set_volume(0.5)
                                options.music_button_text = "Music: On"
                        elif options.sound_button.collidepoint(mouse_pos):
                            current_volume = player_sword_miss[0].get_volume()
                            new_volume = 0 if current_volume > 0 else 0.5
                            for sound_list in [player_sword_miss, player_sword_hit, player_damage]:
                                for sound in sound_list:
                                    sound.set_volume(new_volume)
                            options.sound_button_text = f"Sound: {'On' if new_volume > 0 else 'Off'}"
                        elif options.agent_button.collidepoint(mouse_pos):
                            if PPO and GAME_STATE["agent_model"]:
                                GAME_STATE["agent_mode"] = not GAME_STATE["agent_mode"]
                                print(f"Agent mode toggled: {'ON' if GAME_STATE['agent_mode'] else 'OFF'}")
                                options.agent_button_text = f"Agent Mode: {'On' if GAME_STATE['agent_mode'] else 'Off'}"
                            else:
                                print("Cannot enable Agent Mode: Model not loaded.")
                                options.agent_button_text = "Agent Mode: Unavailable"
                        elif options.debug_button.collidepoint(mouse_pos):
                            DEBUG_MODE = not DEBUG_MODE
                            print(f"Debug mode toggled: {'ON' if DEBUG_MODE else 'OFF'}")
                            options.debug_mode = DEBUG_MODE

                    elif GAME_STATE["status"] == "death_screen":
                        if death_screen.restart_button.collidepoint(mouse_pos):
                            obs, info = env.reset()
                            GAME_STATE["status"] = "running"
                            play_music(BATTLE_MUSIC, force_restart=True) # Restart battle music
                        elif death_screen.main_menu_button.collidepoint(mouse_pos):
                            GAME_STATE["status"] = "mainmenu"
                            play_music(MENU_MUSIC, force_restart=True)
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
                    pygame.mouse.set_visible(False) # Hide cursor
                    # Capture the screen before showing the death menu
                    try:
                        pygame.image.save(screen, get_path("_images", "before_death_screen.png"))
                    except pygame.error as e:
                        print(f"Could not save death screen image: {e}")
                    pygame.mouse.set_visible(True) # Show cursor again for menu
                    death_screen.player = env.player # Update with final player state
                    death_screen.field = env.field
                    death_screen.setup(env.player, env.field)
                    GAME_STATE["status"] = "death_screen"
                else:
                    run = False

            if GUI_ENABLED:
                env.render()

        elif GUI_ENABLED: # Handle drawing of menus
            if GAME_STATE["status"] == "start_screen":
                start_screen.draw(screen, snowflakes, 0, pygame.time.get_ticks())
                cursor.draw(screen)
                if pygame.time.get_ticks() - start_screen_timer_start > 5000: # 5 seconds
                    GAME_STATE["status"] = "mainmenu"
                play_music(INTRO_MUSIC, force_restart=False) # Ensure intro music is playing
            elif GAME_STATE["status"] == "mainmenu":
                main_menu.draw(screen, pygame.time.get_ticks(), 0)
                cursor.draw(screen)
                play_music(MENU_MUSIC, force_restart=False) # Ensure menu music is playing
            elif GAME_STATE["status"] == "options":
                options.draw(screen, snowflakes)

                cursor.draw(screen)
            elif GAME_STATE["status"] == "death_screen":
                death_screen.draw(env.enemies)
                pygame.mouse.set_visible(False)
                cursor.draw(screen)

            pygame.display.flip()
            pygame.time.Clock().tick(60)

    # --- Cleanup ---
    env.close()
    if GUI_ENABLED:
        pygame.quit()

    print("Game Closed.")