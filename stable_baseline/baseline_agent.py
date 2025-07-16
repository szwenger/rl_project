import gymnasium
from stable_baselines3 import A2C, DQN, SAC, TD3
from stable_baselines3 import PPO # Import for PPO, was used in the initial code

import sys
import os
from datetime import datetime

ENVIRONMENT_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'gymnasium_env'))
sys.path.append(ENVIRONMENT_PATH)

#from environment import KnightsFuryEnv_CONTINUOUS as KnightsFuryEnv # change depending on the model used

CODE_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'Knights_Fury\\code'))
sys.path.append(CODE_PATH)

from game_headless import KnightsFuryEnv  # Import the custom environment

# --- TENSORBOARD SETUP ---
os.environ["TF_ENABLE_ONEDNN_OPTS"] = "0"

# Define the directory where logs will be stored.
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
LOG_DIR = os.path.join(SCRIPT_DIR, "logs/")

# Create the KnightsFury environment from the custom module
env = KnightsFuryEnv(render_mode="headless")

# Create the model
model = PPO(
    "MlpPolicy",
    env,
    verbose=1,
    tensorboard_log=LOG_DIR
)

# Train the model
timesteps = int(input("Enter the number of desired timesteps: ")) # Adjust the number of timesteps as needed
model.learn(total_timesteps=timesteps)

policy = model.policy
# print("Policy:", policy)

# Logic for saving the model
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

# Define the full path for the new model file
model_name = f"ppo_knights-fury_{timesteps}-timesteps_{datetime.now().strftime('%Y-%m-%d_%H-%M-%S')}.zip"
save_path = os.path.join(SCRIPT_DIR, model_name)

# Save the model
model.save(save_path)

print(f"Model saved to: {save_path}\n")

print(f"TensorBoard logs saved in: {LOG_DIR}")
print("\nTo view training results, run the following command in your terminal:")
print(f"tensorboard --logdir {LOG_DIR}")

env.close()