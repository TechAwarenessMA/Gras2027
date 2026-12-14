# Reversi Web Game Documentation

## Overview
This project is a modern, responsive implementation of the classic board game Reversi (also known as Othello) using HTML, CSS, and JavaScript. The game allows users to play against another human (Player vs Player) or against a simple computer AI (Player vs Computer). The UI is designed to be visually appealing and works seamlessly on both desktop and mobile devices.

## Features
- **Responsive Design:** The game board and controls adapt to any screen size using CSS Grid and Flexbox.
- **Smooth Animations:** Discs flip with a 3D animation when their color changes, providing a visually pleasing experience.
- **Two Game Modes:**
  - Player vs Player (PvP): Two users can play against each other on the same device.
  - Player vs Computer (PvC): Play against a simple AI that chooses moves to maximize flipped discs.
- **Game Status:** Displays whose turn it is, and announces the winner or a tie at the end of the game.
- **Valid Move Enforcement:** Only legal moves are allowed, and the game automatically passes turns if a player has no valid moves.

## File Structure
```
/Users/erfan/Downloads/test/
├── index.html      # Main HTML file
├── style.css       # CSS for layout, responsiveness, and animations
├── game.js         # JavaScript game logic and UI interaction
├── DOCS.md         # Project documentation (this file)
```

## How to Play
1. **Open `index.html` in your browser.**
2. **Choose a game mode:**
   - Click "Player vs Player" to play with another person.
   - Click "Player vs Computer" to play against the AI.
3. **Gameplay:**
   - Players take turns placing discs on the board.
   - A move must flip at least one of the opponent's discs.
   - Discs are flipped with a smooth animation.
   - If a player has no valid moves, the turn is passed.
   - The game ends when neither player can move.
   - The player with the most discs wins.

## Technical Details
### HTML (`index.html`)
- Contains the main game container, control buttons, board, and status display.
- Loads the CSS and JavaScript files.

### CSS (`style.css`)
- Uses CSS Grid for the board layout and Flexbox for the container.
- Responsive design ensures usability on all devices.
- Implements a 3D flip animation for discs using `transform` and `transition`.
- `.disc` elements have front and back faces for smooth color transitions.

### JavaScript (`game.js`)
- **Board Representation:** 2D array (`board`) with values for empty, black, and white cells.
- **Game Logic:** Handles move validation, disc flipping, turn management, and win detection.
- **Animation:** When a disc is placed or flipped, a 3D flip animation is triggered.
- **AI:** The computer chooses moves that flip the most discs (greedy strategy).
- **Event Handling:** Buttons for mode selection and click events for board cells.
- **Status Updates:** Displays current turn and game results.
- **Comments:** The code is thoroughly commented for clarity and maintainability.

## Customization & Extensibility
- **AI Improvements:** The current AI is simple; you can enhance it with more advanced algorithms (e.g., Minimax, Monte Carlo Tree Search).
- **UI Enhancements:** Add sound effects, themes, or improved mobile controls.
- **Game Variants:** Support for different board sizes or custom rules.

## Accessibility & Best Practices
- Uses semantic HTML and ARIA roles where appropriate.
- Ensures all interactive elements are keyboard accessible.
- Animations are smooth and do not hinder usability.

## Credits & References
- Inspired by classic Reversi/Othello board games.
- Responsive and animation techniques based on 2025 best practices.
- For more on Reversi strategy and rules, see [Wikipedia](https://en.wikipedia.org/wiki/Reversi).

## License
This project is open source and free to use for educational and personal purposes.

---

For questions, improvements, or bug reports, please contact the project maintainer.
