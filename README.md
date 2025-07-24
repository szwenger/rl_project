# Knight's Fury - Reinforcement Learning Project

![Image](Knights_Fury/_images/_readme_images/readme_image.png)
---

## 🌟 Key Features

*   **Classic Survival Gameplay**: Face increasingly difficult waves of diverse enemies.
*   **Human & Agent Modes**: Play the game yourself or watch a trained AI agent take control.
*   **Reinforcement Learning Environment**: A fully-featured `Gymnasium` environment allows for training custom RL agents.
*   **Trainable AI**: Use the provided scripts to train a PPO (Proximal Policy Optimization) agent from scratch.
*   **Configuration-driven**: Game parameters and agent rewards can be easily tweaked in a `config.json` file.
*   **High Score System**: Your best scores are saved locally.

## 🛠️ Engines/Libraries Used

*   **[Python 3](https://www.python.org/)**
*   **[Pygame](https://www.pygame.org/)**: For the game engine, rendering, and sound.
*   **[Gymnasium](https://gymnasium.farama.org/)**: As the interface for the reinforcement learning environment.
*   **[Stable-Baselines3](https://stable-baselines3.readthedocs.io/)**: For implementing and training the PPO agent.
*   **[NumPy](https://numpy.org/)**: For numerical operations.



## 📂 Folder Structure

The repository is organized to separate the game's source code, assets, and the reinforcement learning components.

```
.
├── Knights_Fury/
│   ├── code/                  # Main game source code (.py files)
│   │   ├── game_headless.py   # Main entry point for the game and RL environment
│   │   ├── player.py          # Player class
│   │   ├── enemy.py           # Enemy classes (Goblin, Orc, etc.)
│   │   ├── constants.py       # Game constants, asset loading
│   │   ├── config.json        # Configuration for rewards and player stats
│   │   └── ...                # Other game modules (menu, cursor, etc.)
│   ├── _images/               # All game images and sprites
│   ├── _sounds/               # All game music and sound effects
│   ├── _resources/            # Fonts and other resources like highscore.txt
│   └── requirements.txt       # Python package dependencies
│
├── stable_baseline/
│   ├── baseline_agent.py      # Script for training the agent
│   ├── model_to_be_loaded.zip # Default model for the agent to use
│   └── logs/                  # Directory for TensorBoard training logs
│
└── README.md                  # This file
```

## ⚙️ Installation

To get the game running on your local machine, follow these steps.

**1. Prerequisites**
*   Make sure you have Python 3.12+ installed.

**2. Clone the Repository**
```bash
git clone https://gitlab.rlp.net/szwenger/rl_project
cd rl_project
```

**3. Install Dependencies**
The required Python packages are listed in the `requirements.txt` file.
```bash
pip install -r Knights_Fury/requirements.txt
```

## 🎮 How to Play

The main entry point for the game is `game_headless.py`.

### Human Mode

Run the following command:
   ```bash
   python Knights_Fury/code/game_headless.py
   ```

Use the in-game menus to start. **Controls**: Use **W, A, S, D** to move and the **Mouse** to aim and attack (Left Click).

### Agent Mode

1.  Launch the game as described above.
2.  From the Main Menu, go to **Options**.
3.  Click the "Agent Mode" button to toggle it **ON**.
4.  Go back to the Main Menu and click **Start**.

The pre-trained agent located at `stable_baseline/model_to_be_loaded.zip` will now control the player.

## 🤖 How to Train the Agent

You can train your own agent using the provided training script.

**1. Configure Training Parameters (Optional)**
*   Open `Knights_Fury/code/config.json` to adjust rewards for the agent's actions (`on_kill_enemy`, `on_get_hit`, etc.) or change the player's attack cooldown.

**2. Run the Training Script**
Navigate to the `stable_baseline` directory and run the script:
*   ```bash
    python stable_baseline/baseline_agent.py
    ```
The script will instantiate a headless version of the game and prompt you for the number of desired timesteps, it should be trained for. After entering your number of timesteps, it will begin training and print the logs to the console. 

A new model file (`.zip`) will be saved in the `stable_baseline` directory upon completion.

**3. Monitor Training with TensorBoard**
You can visualize the agent's learning progress (e.g., rewards, episode length) using TensorBoard.

*   While the agent is training, open a new terminal, activate the virtual environment, and run:
    ```bash
    tensorboard --logdir=stable_baseline/logs/
    ```
*   Open the URL provided in your browser (`http://localhost:6006/`).

### Loading the Trained Model

The trained model will be saved in the `stable_baseline` directory as a `.zip` file. You can specify the filename in the `baseline_agent.py` script or use the default name.
The default name is stored with the following naming convention: 

```python
    ppo_knights-fury_{timesteps}-timesteps_acd-{attack_cooldown}ms_{datetime.now().strftime('%Y-%m-%d_%H-%M-%S')}.zip
```
with 
*   `{timesteps}` being the number of timesteps the agent was trained for
*   `{attack_cooldown}` being the attack cooldown in milliseconds
*   `{datetime.now().strftime('%Y-%m-%d_%H-%M-%S')}` being the current date and time

You can load the new model in the game by copying the `.zip`, renaming it into `model_to_be_loaded` and placing it in `stable_baseline/model_to_be_loaded.zip`.

---

## 🙏 Acknowledgements
*   **Origin**: The game itself was programmed by Maximilian Schubert and me, Simon Zwenger, as part of our Introduction into Programming course at JGU Mainz.
*   **Music & SFX**: [Minifantasy - Dungeon Music](<https://leohpaz.itch.io/minifantasy-dungeon-music-pack>) and [Minifantasy - Dungeon SFX](<https://leohpaz.itch.io/minifantasy-dungeon-sfx-pack>) by Leohpaz.
*   **Font**: [Public Pixel Font](<https://somepx.itch.io/public-pixel-font>) by Somepx.