import gymnasium
from stable_baselines3 import A2C, DQN, SAC, TD3
from stable_baselines3 import PPO # Import for PPO, was used in the initial code

import sys
import os

# Ensure the custom environment is in the Python path
ENVIRONMENT_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'gymnasium_env'))
sys.path.append(ENVIRONMENT_PATH)

from environment import KnightsFuryEnv_CONTINUOUS as KnightsFuryEnv # change depending on the model used

# Create the KnightsFury environment from the custom module
env = KnightsFuryEnv()

# Create the model
model = TD3(
    "MlpPolicy",
    env,
    verbose=1
)

# Train the model
model.learn(total_timesteps=10_000)

policy = model.policy
print("Policy:", policy)

# Save the model
model.save("td3_knights_fury")

# Load the model
#loaded_model = TD3.load("td3_knights_fury", env=env)