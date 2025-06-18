import gymnasium
from stable_baselines3 import PPO

import sys
import os

ENVIRONMENT_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'gymnasium_env'))
sys.path.append(ENVIRONMENT_PATH)

from environment import KnightsFuryEnv

env = KnightsFuryEnv()

model = PPO("MlpPolicy", env, verbose=1)
model.learn(total_timesteps=10_000)

policy = model.policy
print("Policy:", policy)