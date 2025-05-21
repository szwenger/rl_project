# KNIGHT'S FURY

## by Simon Zwenger and Max Schubert


![Screenshot](_images/_readme_images/readme_image.png)

### Description:
Knight's Fury is a 2D Wave-Survival-Game, where you play as a knight in a top-down view and have to survive waves of enemies. Your attack options are a sword swing and arrows, if you manage to slay the archer holding them. The game is written in Python using the Pygame library.

### Controls:
- WASD to move
- Mouse to aim
- Left Mouse Button to attack with sword
- Right Mouse Button to shoot arrows
- ESC to pause the game

### Requirements:
- Python 3.8 or higher
- Pygame 2.0 or higher

### How to run:
1. Clone the repository:
   ```bash
   git clone git@gitlab.rlp.net:szwenger/rl_project.git
   ```
2. Navigate to the project directory:
   ```bash
   cd rl_project\Knights_Fury
   ```
3. Install the required packages:
   ```bash
    pip install -r requirements.txt
    ```
4. Launch the game:
   ```bash
   python code\game.py
   ```

### Roadmap or Things-To-Do:

- Attack Range (Rec or Circle) DONE
- Highscore List
- Working Options (Sound On Off)sd
- Set a limit to arrows, that the player can carry and arrow-cooldown DONE
- New Textures for Orc, Ogre - DONE
- More Info on SideMenu (Wave Number, current score, Lives (with graphicx)) ~ DONE 
- Build Welcome Screen (with nice grafix) DONE
- Archer Enemy (fix arrows) - DONE
- balance enemies - DONE

- Optional Features:
    - Player Classes
    - Pet Wolf (simple AI, attack´s in intervalls, the rest of the time roams around player)
    - Loading Bar for current wave (showing killing progress)
    - destroy arrows when hit with sword
    - difficulty slider (player can´t move when hitting)
    - death animations
