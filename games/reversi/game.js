// Reversi Game Logic
// Board constants
const BOARD_SIZE = 8; // Standard Reversi board is 8x8
const EMPTY = 0, BLACK = 1, WHITE = 2; // Cell states

// Game state variables
let board = []; // 2D array representing the board
let currentPlayer = BLACK; // Current player (BLACK or WHITE)
let gameMode = 'pvp'; // 'pvp' for player vs player, 'cpu' for player vs computer
let gameOver = false; // Flag for game over

// DOM elements
const boardDiv = document.getElementById('board'); // Board container
const statusDiv = document.getElementById('status'); // Status message
const pvpBtn = document.getElementById('player-vs-player'); // PvP button
const cpuBtn = document.getElementById('player-vs-computer'); // PvC button

// Initialize the board to the starting position
function initBoard() {
  board = Array.from({length: BOARD_SIZE}, () => Array(BOARD_SIZE).fill(EMPTY)); // Empty board
  // Set up the four starting discs
  board[3][3] = WHITE;
  board[3][4] = BLACK;
  board[4][3] = BLACK;
  board[4][4] = WHITE;
  currentPlayer = BLACK; // Black always starts
  gameOver = false;
  renderBoard(); // Draw the board
  updateStatus(); // Show current status
}

// Render the board and discs
function renderBoard() {
  boardDiv.innerHTML = '';
  for (let r = 0; r < BOARD_SIZE; r++) {
    for (let c = 0; c < BOARD_SIZE; c++) {
      const cell = document.createElement('div');
      cell.className = 'cell';
      cell.dataset.row = r;
      cell.dataset.col = c;
      // If cell is not empty, add a disc with front/back faces for animation
      if (board[r][c] !== EMPTY) {
        const disc = document.createElement('div');
        disc.className = 'disc';
        // Front face: current color
        const front = document.createElement('div');
        front.className = 'disc-face ' + (board[r][c] === BLACK ? 'black' : 'white') + ' front';
        // Back face: color after flip
        const back = document.createElement('div');
        back.className = 'disc-face ' + (board[r][c] === WHITE ? 'black' : 'white') + ' back';
        disc.appendChild(front);
        disc.appendChild(back);
        cell.appendChild(disc);
      }
      // Add click handler for moves
      cell.onclick = () => handleMove(r, c);
      boardDiv.appendChild(cell);
    }
  }
}

// Update the status message (whose turn, winner, etc.)
function updateStatus() {
  if (gameOver) {
    const [blackCount, whiteCount] = countDiscs();
    let winner = '';
    if (blackCount > whiteCount) winner = 'Black wins!';
    else if (whiteCount > blackCount) winner = 'White wins!';
    else winner = "It's a tie!";
    statusDiv.textContent = `Game Over. ${winner} (Black: ${blackCount}, White: ${whiteCount})`;
  } else {
    statusDiv.textContent = (currentPlayer === BLACK ? 'Black' : 'White') + "'s turn";
  }
}

// Handle a move at (row, col)
function handleMove(row, col) {
  // Ignore if game is over or cell is not empty
  if (gameOver || board[row][col] !== EMPTY) return;
  // Get all discs to flip for this move
  const flips = getFlips(row, col, currentPlayer);
  if (flips.length === 0) return; // Invalid move
  board[row][col] = currentPlayer; // Place disc

  // Animate the placed disc (flip effect)
  setTimeout(() => {
    renderBoard();
    const cell = boardDiv.children[row * BOARD_SIZE + col];
    const disc = cell.querySelector('.disc');
    if (disc) {
      disc.classList.add('flipping');
      setTimeout(() => {
        disc.classList.remove('flipping');
      }, 500);
    }
  }, 10);

  // Animate each flipped disc with a delay for a nice effect
  flips.forEach(([r, c], i) => {
    setTimeout(() => {
      board[r][c] = currentPlayer;
      renderBoard();
      const cell = boardDiv.children[r * BOARD_SIZE + c];
      const disc = cell.querySelector('.disc');
      if (disc) {
        disc.classList.add('flipping');
        setTimeout(() => {
          disc.classList.remove('flipping');
        }, 500);
      }
    }, 100 + i * 60);
  });

  // After all animations, switch player and check for valid moves
  setTimeout(() => {
    currentPlayer = 3 - currentPlayer; // Switch player
    renderBoard();
    // If no valid move for next player, check for game over
    if (!hasValidMove(currentPlayer)) {
      if (!hasValidMove(3 - currentPlayer)) {
        gameOver = true;
      } else {
        currentPlayer = 3 - currentPlayer;
      }
    }
    updateStatus();
    // If playing against computer and it's computer's turn, make AI move
    if (gameMode === 'cpu' && currentPlayer === WHITE && !gameOver) {
      setTimeout(cpuMove, 500);
    }
  }, 100 + flips.length * 60 + 10);

  // Redundant checks for edge cases (can be removed)
  if (!hasValidMove(currentPlayer)) {
    if (!hasValidMove(3 - currentPlayer)) {
      gameOver = true;
    } else {
      currentPlayer = 3 - currentPlayer;
    }
  }
  updateStatus();
  if (gameMode === 'cpu' && currentPlayer === WHITE && !gameOver) {
    setTimeout(cpuMove, 500);
  }
}

// Get all discs that would be flipped for a move at (row, col) by 'player'
function getFlips(row, col, player) {
  // All 8 directions
  const directions = [
    [-1, -1], [-1, 0], [-1, 1],
    [0, -1],         [0, 1],
    [1, -1], [1, 0], [1, 1]
  ];
  let flips = [];
  // Check each direction
  for (const [dr, dc] of directions) {
    let r = row + dr, c = col + dc, line = [];
    // Traverse in direction while finding opponent discs
    while (r >= 0 && r < BOARD_SIZE && c >= 0 && c < BOARD_SIZE && board[r][c] === 3 - player) {
      line.push([r, c]);
      r += dr; c += dc;
    }
    // If ended on player's own disc, add all in line to flips
    if (line.length && r >= 0 && r < BOARD_SIZE && c >= 0 && c < BOARD_SIZE && board[r][c] === player) {
      flips = flips.concat(line);
    }
  }
  return flips;
}

// Check if 'player' has any valid moves
function hasValidMove(player) {
  for (let r = 0; r < BOARD_SIZE; r++) {
    for (let c = 0; c < BOARD_SIZE; c++) {
      if (board[r][c] === EMPTY && getFlips(r, c, player).length) return true;
    }
  }
  return false;
}

// Count the number of black and white discs on the board
function countDiscs() {
  let black = 0, white = 0;
  for (let r = 0; r < BOARD_SIZE; r++) {
    for (let c = 0; c < BOARD_SIZE; c++) {
      if (board[r][c] === BLACK) black++;
      else if (board[r][c] === WHITE) white++;
    }
  }
  return [black, white];
}

// Computer AI move (simple: pick move that flips most discs)
function cpuMove() {
  let bestMove = null, maxFlips = 0;
  // Check all possible moves
  for (let r = 0; r < BOARD_SIZE; r++) {
    for (let c = 0; c < BOARD_SIZE; c++) {
      if (board[r][c] === EMPTY) {
        const flips = getFlips(r, c, WHITE);
        if (flips.length > maxFlips) {
          maxFlips = flips.length;
          bestMove = [r, c];
        }
      }
    }
  }
  // Play best move, or pass if none
  if (bestMove) {
    handleMove(bestMove[0], bestMove[1]);
  } else {
    // No valid move, pass turn
    currentPlayer = BLACK;
    updateStatus();
  }
}

// Button handlers for game mode selection
pvpBtn.onclick = () => {
  gameMode = 'pvp';
  initBoard();
};
cpuBtn.onclick = () => {
  gameMode = 'cpu';
  initBoard();
};

// Start the game
initBoard();
