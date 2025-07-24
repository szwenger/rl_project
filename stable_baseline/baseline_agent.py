import gymnasium
from stable_baselines3 import A2C, DQN, SAC, TD3
from stable_baselines3 import PPO # Import for PPO, was used in the initial code

import sys
import os
import json
import time
from datetime import datetime

""" Deprecated: This script is no longer used for training. The training is now done in the game_headless.py script itself.
ENVIRONMENT_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'gymnasium_env'))
sys.path.append(ENVIRONMENT_PATH)
"""

CODE_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'Knights_Fury\\code'))
sys.path.append(CODE_PATH)

from game_headless import KnightsFuryEnv  # Import the custom environment

# --- load the config file ---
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
            "player_attack_cooldown": 1000
        }

config = load_config()

# --- TENSORBOARD SETUP ---
os.environ["TF_ENABLE_ONEDNN_OPTS"] = "0"

# Define the directory where logs will be stored.
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
LOG_DIR = os.path.join(SCRIPT_DIR, "logs/")

# Create the KnightsFury environment from the custom module
env = KnightsFuryEnv(render_mode="headless")

# --- Configure model parameters ---
timesteps = int(input("Enter the number of desired timesteps: "))       # Adjust the number of timesteps as needed
attack_cooldown = config['player_attack_cooldown']                      # Load the attack cooldown from the config
print(f"Using attack cooldown: {attack_cooldown} ms")

# Sanity Check
if timesteps <= 0 or not isinstance(timesteps, int):
    raise ValueError("Timesteps must be a positive integer.")

# Create the model
model = PPO(
    "MlpPolicy",
    env,
    verbose=1,
    tensorboard_log=LOG_DIR
)

# Train the model for the specified number of timesteps
start_time = time.time()
model.learn(
    total_timesteps=timesteps,
    tb_log_name=f"ppo_knights-fury_{timesteps}-timesteps_acd-{attack_cooldown}ms_{datetime.now().strftime('%Y-%m-%d_%H-%M-%S')}"
)

# Saving the model
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

# Define the full path for the new model file
model_name = f"ppo_knights-fury_{timesteps}-timesteps_acd-{attack_cooldown}ms_{datetime.now().strftime('%Y-%m-%d_%H-%M-%S')}.zip"
save_path = os.path.join(SCRIPT_DIR, model_name)

# Save the model
model.save(save_path)

print("Trained for: ", round((time.time() - start_time)/60, 2), "minutes")
print(f"Model saved to: {save_path}\n")

print(f"TensorBoard logs saved in: {LOG_DIR}")
print("\nTo view training results, run the following command in your terminal:")
print(f"tensorboard --logdir {LOG_DIR}")

env.close()