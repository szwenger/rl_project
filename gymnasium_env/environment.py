import gymnasium as gym
from gymnasium import spaces
import numpy as np

import sys
import os
# Dynamically add the game directory to sys.path
GAME_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'Knights_Fury', 'code'))
sys.path.append(GAME_PATH)

from field import Field
from player import Player
from enemy import SmallGoblin

class KnightsFuryEnv(gym.Env):
    metadata = {"render_modes": ["human"], "render_fps": 60}

    def __init__(self, render_mode=None):
        super().__init__()

        self.render_mode = render_mode
        self.field = Field()
        self.player = Player(self.field)
        self.enemies = [SmallGoblin(self.field)]

        # Define action and observation space
        # Actions: 0=Idle, 1=Up, 2=Down, 3=Left, 4=Right, 5=Attack
        self.action_space = spaces.Discrete(6)

        # Observation: player x/y, player HP, enemy x/y/distance/hp for first N enemies (padded)
        self.observation_space = spaces.Box(low=0.0, high=1.0, shape=(10,), dtype=np.float32)

        self.max_enemies = 1  # Simplify for now

    def _get_obs(self):
        player_x = self.player.x / self.field.sidelength
        player_y = self.player.y / self.field.sidelength
        player_hp = self.player.health

        enemy = self.enemies[0]
        enemy_x = enemy.x / self.field.sidelength
        enemy_y = enemy.y / self.field.sidelength
        enemy_hp = enemy.health
        dx = enemy_x - player_x
        dy = enemy_y - player_y
        dist = np.sqrt(dx ** 2 + dy ** 2)

        obs = np.array([player_x, player_y, player_hp, enemy_x, enemy_y, enemy_hp, dx, dy, dist, 0.0], dtype=np.float32)
        return obs

    def reset(self, seed=None, options=None):
        super().reset(seed=seed)
        self.field = Field()
        self.player = Player(self.field)
        self.enemies = [SmallGoblin(self.field)]
        return self._get_obs(), {}

    def step(self, action):
        # Process movement
        dx, dy = 0, 0
        if action == 1: dy = -1  # Up
        elif action == 2: dy = 1   # Down
        elif action == 3: dx = -1  # Left
        elif action == 4: dx = 1   # Right

        if dx != 0 or dy != 0:
            self.player.x = np.clip(self.player.x + dx * self.player.movespeed, 0, self.field.sidelength - self.player.size[0])
            self.player.y = np.clip(self.player.y + dy * self.player.movespeed, 0, self.field.sidelength - self.player.size[1])
            self.player.rect.topleft = (self.player.x, self.player.y)
            self.player.middle = (self.player.x + self.player.size[0] / 2, self.player.y + self.player.size[1] / 2)

        # Process attack
        if action == 5:
            hit = self.player.check_hit(pygame.Surface(self.field.size), self.enemies)
            for i in hit:
                self.enemies[i].health -= 1

        # Remove dead enemies
        self.enemies = [e for e in self.enemies if e.health > 0]

        # Update enemies
        for enemy in self.enemies:
            enemy.update(self.player.position, self.player.rect, enemy.speed, self.enemies)
            if enemy.hitplayer:
                self.player.health -= 1
                enemy.hitplayer = False

        terminated = self.player.health <= 0
        reward = 1.0 if len(self.enemies) == 0 else -0.01
        info = {}

        return self._get_obs(), reward, terminated, False, info

    def render(self):
        if self.render_mode == "human":
            print("Rendering not yet implemented.")

    def close(self):
        pass
