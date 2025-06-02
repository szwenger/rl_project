import gymnasium as gym
from gymnasium import spaces

import sys
import os
# Dynamically add the game directory to sys.path
GAME_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'Knights_Fury', 'code'))
sys.path.append(GAME_PATH)

from player import Player
from enemy import SmallGoblin, Orc, archer
from field import Field

class KnightsFuryEnv(gym.Env):
    def __init__(self):
        super(KnightsFuryEnv, self).__init__()

        self.field = Field()
        self.player = Player(self.field)
        self.enemies = [SmallGoblin(self.field)]

        # Action space: [0: idle, 1: up, 2: down, 3: left, 4: right, 5: sword, 6: arrow]
        self.action_space = spaces.Discrete(7)

        # Observation: Flattened positions and health
        self.observation_space = spaces.Box(low=0, high=1, shape=(10,), dtype=np.float32)

        self.max_arrows = 10
        self.max_enemies = 5

        self.reset()

    def _get_obs(self):
        """Return normalized observation: player x/y, health, arrow count, then enemy x/y and health."""
        obs = [
            self.player.x / self.field.sidelength,
            self.player.y / self.field.sidelength,
            self.player.health / 5,
            self.player.arrowcount / self.max_arrows,
            ]

        for i in range(self.max_enemies):
            if i < len(self.enemies):
                enemy = self.enemies[i]
                obs.extend([
                    enemy.x / self.field.sidelength,
                    enemy.y / self.field.sidelength,
                    enemy.health / 5
                ])
            else:
                obs.extend([0, 0, 0])  # pad if fewer enemies

        return np.array(obs[:10], dtype=np.float32)

    def step(self, action):
        reward = 0
        done = False
        info = {}

        # --- Handle actions ---
        if action == 1: self.player.y = max(0, self.player.y - self.player.movespeed)
        if action == 2: self.player.y = min(self.field.sidelength, self.player.y + self.player.movespeed)
        if action == 3: self.player.x = max(0, self.player.x - self.player.movespeed)
        if action == 4: self.player.x = min(self.field.sidelength, self.player.x + self.player.movespeed)
        if action == 5:  # sword
            hit_idxs = self.player.check_hit(None, self.enemies)
            for idx in sorted(hit_idxs, reverse=True):
                self.enemies[idx].health -= 1
                if self.enemies[idx].health <= 0:
                    self.enemies.pop(idx)
                    reward += 1
        if action == 6 and self.player.arrowcount > 0:  # arrow
            self.player.arrowcount -= 1
            # Simulate hit chance
            if np.random.rand() < 0.3:
                if self.enemies:
                    self.enemies[0].health -= 1
                    if self.enemies[0].health <= 0:
                        self.enemies.pop(0)
                        reward += 1

        # --- Update state ---
        self.player.position = (self.player.x, self.player.y)
        self.player.rect.topleft = (int(self.player.x), int(self.player.y))

        for enemy in self.enemies:
            enemy.update((self.player.x, self.player.y), self.player.rect, enemy.speed, self.enemies)
            if enemy.hitplayer:
                self.player.health -= 1
                enemy.hitplayer = False

        if self.player.health <= 0:
            done = True
            reward -= 10

        obs = self._get_obs()
        return obs, reward, done, info

    def reset(self, seed=None, options=None):
        super().reset(seed=seed)
        self.field = Field()
        self.player = Player(self.field)
        self.enemies = [SmallGoblin(self.field)]
        return self._get_obs(), {}

    def render(self):
        pass  # Optional: hook into your game drawing if needed

    def close(self):
        pass
