import gymnasium as gym
from gymnasium import spaces
import numpy as np
import math
import pygame # Not sure if I want to keep this import, but it might be needed for now ... headless mode /w pyamge not working yet

import sys
import os
# Dynamically add the game directory to sys.path
GAME_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'Knights_Fury', 'code'))
sys.path.append(GAME_PATH)

from field import Field
from player import Player
from enemy import SmallGoblin

class KnightsFuryEnv_DISCRETE(gym.Env):
    metadata = {"render_modes": ["human", "headless"], "render_fps": 60}

    def __init__(self, render_mode=None):
        super().__init__()

        self.render_mode = render_mode
        self.field = Field()
        self.player = Player(self.field)
        self.enemies = [SmallGoblin(self.field)]

        # Define action and observation space
        # Actions:
        # 0=Idle
        # 1=Move Up
        # 2=Move Up-Right
        # 3=Move Right
        # 4=Move Down-Right
        # 5=Move Down
        # 6=Move Down-Left
        # 7=Move Left
        # 8=Move Up-Left
        # 9=Attack Up
        # 10=Attack Up-Right
        # 11=Attack Right
        # 12=Attack Down-Right
        # 13=Attack Down
        # 14=Attack Down-Left
        # 15=Attack Left
        # 16=Attack Up-Left

        self.action_space = spaces.Discrete(17)

        # Observation: player x/y, player HP, enemy x/y/distance/hp for first N enemies (padded)
        self.observation_space = spaces.Box(low=0.0, high=1.0, shape=(10,), dtype=np.float32)

        self.max_enemies = 1  # Simplify for now

    def _get_obs(self):
        player_x = self.player.x / self.field.sidelength
        player_y = self.player.y / self.field.sidelength
        player_hp = self.player.health

        # Handle empty enemies list
        if len(self.enemies) > 0:
            enemy = self.enemies[0]
            enemy_x = enemy.x / self.field.sidelength
            enemy_y = enemy.y / self.field.sidelength
            enemy_hp = enemy.health
            dx = enemy_x - player_x
            dy = enemy_y - player_y
            dist = np.sqrt(dx**2 + dy**2)
        else:
            enemy_x = enemy_y = enemy_hp = dx = dy = dist = 0.0

        return np.array([
            player_x, player_y, player_hp,
            enemy_x, enemy_y, enemy_hp,
            dx, dy, dist,
            0.0  # Additional placeholder for future use
        ], dtype=np.float32)

    def reset(self, seed=None, options=None):
        super().reset(seed=seed)
        self.field = Field()
        self.player = Player(self.field)
        self.enemies = [SmallGoblin(self.field)]
        return self._get_obs(), {}

    def step(self, action):
        reward = 0.0
        terminated = False
        truncated = False
        info = {}

        # Movement handling for actions 1-8
        if 1 <= action <= 8:
            # Define movement directions (8 directions)
            dirs = [
                (0, -1),   # Up
                (1, -1),   # Up-Right
                (1, 0),    # Right
                (1, 1),    # Down-Right
                (0, 1),    # Down
                (-1, 1),   # Down-Left
                (-1, 0),   # Left
                (-1, -1)   # Up-Left
            ]
            dx, dy = dirs[action - 1]
            # Normalize direction to prevent faster diagonal movement
            length = math.hypot(dx, dy)
            if length > 0:
                dx /= length
                dy /= length
            # Update player position with bounds checking
            self.player.x = np.clip(self.player.x + dx * self.player.movespeed, 0, self.field.sidelength - self.player.size[0])
            self.player.y = np.clip(self.player.y + dy * self.player.movespeed, 0, self.field.sidelength - self.player.size[1])
            self.player.rect.topleft = (self.player.x, self.player.y)
            self.player.middle = (self.player.x + self.player.size[0]/2, self.player.y + self.player.size[1]/2)

        # Attack handling for actions 9-16
        if 9 <= action <= 16:
            attack_dir = action - 9
            # Define attack directions (8 directions)
            dirs = [
                (0, -1),   # Attack Up
                (1, -1),   # Attack Up-Right
                (1, 0),    # Attack Right
                (1, 1),    # Attack Down-Right
                (0, 1),    # Attack Down
                (-1, 1),   # Attack Down-Left
                (-1, 0),   # Attack Left
                (-1, -1)   # Attack Up-Left
            ]
            dx, dy = dirs[attack_dir]
            # Calculate target position (adjust distance as needed)
            target_x = self.player.middle[0] + dx * 50
            target_y = self.player.middle[1] + dy * 50
            # Perform attack
            hit = self.player.check_hit_headless(pygame.Surface(self.field.size), self.enemies, (target_x, target_y))
            for idx in hit:
                if idx < len(self.enemies):
                    self.enemies[idx].health -= 1

        # Update enemies and check for player damage
        for enemy in self.enemies:
            enemy.update(self.player.position, self.player.rect, enemy.speed, self.enemies)
            if enemy.hitplayer:
                self.player.health -= 1
                enemy.hitplayer = False

        # Remove dead enemies
        self.enemies = [e for e in self.enemies if e.health > 0]

        # Terminate episode if player is dead or all enemies are defeated
        terminated = self.player.health <= 0 or len(self.enemies) == 0

        # Reward structure
        if terminated:
            if len(self.enemies) == 0:
                reward = 10.0  # Positive reward for defeating all enemies
            else:
                reward = -10.0  # Negative reward for player death
        else:
            reward = -0.01  # Small penalty per step

        # Observation with safety check for empty enemies list
        obs = self._get_obs()

        return obs, reward, terminated, truncated, info

    def render(self):
        if self.render_mode == "human":
            print("Rendering in human mode is not implemented yet.")
        elif self.render_mode == "headless":
            # In headless mode, don't render anything visually
            pass

    def close(self):
        pass

class KnightsFuryEnv_CONTINUOUS(gym.Env):
    metadata = {"render_modes": ["human", "headless"], "render_fps": 60}

    def __init__(self, render_mode=None):
        super().__init__()

        self.render_mode = render_mode
        self.field = Field()
        self.player = Player(self.field)
        self.enemies = [SmallGoblin(self.field)]

        # Define continuous action space: movement (x, y) and attack (x, y)
        self.action_space = spaces.Box(low=-1.0, high=1.0, shape=(4,), dtype=np.float32)

        # Observation space remains unchanged
        self.observation_space = spaces.Box(low=0.0, high=1.0, shape=(10,), dtype=np.float32)

        self.max_enemies = 1

    def _get_obs(self):
        player_x = self.player.x / self.field.sidelength
        player_y = self.player.y / self.field.sidelength
        player_hp = self.player.health

        if len(self.enemies) > 0:
            enemy = self.enemies[0]
            enemy_x = enemy.x / self.field.sidelength
            enemy_y = enemy.y / self.field.sidelength
            enemy_hp = enemy.health
            dx = enemy_x - player_x
            dy = enemy_y - player_y
            dist = np.sqrt(dx**2 + dy**2)
        else:
            enemy_x = enemy_y = enemy_hp = dx = dy = dist = 0.0

        return np.array([
            player_x, player_y, player_hp,
            enemy_x, enemy_y, enemy_hp,
            dx, dy, dist,
            0.0
        ], dtype=np.float32)

    def reset(self, seed=None, options=None):
        super().reset(seed=seed)
        self.field = Field()
        self.player = Player(self.field)
        self.enemies = [SmallGoblin(self.field)]
        return self._get_obs(), {}

    def step(self, action):
        reward = 0.0
        terminated = False
        truncated = False
        info = {}

        # Movement handling (action[0], action[1])
        dx, dy = action[0], action[1]
        length = math.hypot(dx, dy)
        if length > 0:
            dx /= length
            dy /= length
        self.player.x = np.clip(self.player.x + dx * self.player.movespeed, 0, self.field.sidelength - self.player.size[0])
        self.player.y = np.clip(self.player.y + dy * self.player.movespeed, 0, self.field.sidelength - self.player.size[1])
        self.player.rect.topleft = (self.player.x, self.player.y)
        self.player.middle = (self.player.x + self.player.size[0]/2, self.player.y + self.player.size[1]/2)

        # Attack handling (action[2], action[3])
        attack_dx, attack_dy = action[2], action[3]
        attack_length = math.hypot(attack_dx, attack_dy)
        if attack_length > 0:
            attack_dx /= attack_length
            attack_dy /= attack_length
        target_x = self.player.middle[0] + attack_dx * 50
        target_y = self.player.middle[1] + attack_dy * 50
        hit = self.player.check_hit_headless(pygame.Surface(self.field.size), self.enemies, (target_x, target_y))
        for idx in hit:
            if idx < len(self.enemies):
                self.enemies[idx].health -= 1

        # Update enemies and check for player damage
        for enemy in self.enemies:
            enemy.update(self.player.position, self.player.rect, enemy.speed, self.enemies)
            if enemy.hitplayer:
                self.player.health -= 1
                enemy.hitplayer = False

        self.enemies = [e for e in self.enemies if e.health > 0]

        terminated = self.player.health <= 0 or len(self.enemies) == 0

        if terminated:
            if len(self.enemies) == 0:
                reward = 10.0
            else:
                reward = -10.0
        else:
            reward = -0.01

        obs = self._get_obs()

        return obs, reward, terminated, truncated, info

    def render(self):
        if self.render_mode == "human":
            print("Rendering in human mode is not implemented yet.")
        elif self.render_mode == "headless":
            pass

    def close(self):
        pass