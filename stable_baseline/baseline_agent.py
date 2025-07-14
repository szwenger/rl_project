import gymnasium
from stable_baselines3 import A2C, DQN, SAC, TD3
from stable_baselines3 import PPO # Import for PPO, was used in the initial code

import sys
import os

ENVIRONMENT_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'gymnasium_env'))
sys.path.append(ENVIRONMENT_PATH)

#from environment import KnightsFuryEnv_CONTINUOUS as KnightsFuryEnv # change depending on the model used

CODE_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'Knights_Fury\code'))
sys.path.append(CODE_PATH)

from game_headless import KnightsFuryEnv  # Import the custom environment

# Create the KnightsFury environment from the custom module
env = KnightsFuryEnv()

# Create the model
model = PPO(
    "MlpPolicy",
    env,
    verbose=1
)

# Train the model
timesteps = 10_000  # Adjust the number of timesteps as needed
model.learn(total_timesteps=timesteps)

policy = model.policy
print("Policy:", policy)

# Save the model
MODEL_SAVE_PATH = os.path.abspath(os.path.join(CODE_PATH, '..', '..'))
model.save(os.path.join(MODEL_SAVE_PATH, f"ppo_knights-fury_{timesteps}-timesteps"))

# Load the model
#loaded_model = TD3.load("td3_knights_fury", env=env)

# Test the model
