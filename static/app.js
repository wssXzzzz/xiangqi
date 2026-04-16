const boardElement = document.getElementById("board");
const boardPlaceholder = document.getElementById("boardPlaceholder");
const boardPlaceholderText = document.getElementById("boardPlaceholderText");
const statusText = document.getElementById("statusText");
const originLabel = document.getElementById("originLabel");
const userBadge = document.getElementById("userBadge");
const modeBadge = document.getElementById("modeBadge");

const authCard = document.getElementById("authCard");
const lobbyCard = document.getElementById("lobbyCard");
const gameCard = document.getElementById("gameCard");

const loginTab = document.getElementById("loginTab");
const registerTab = document.getElementById("registerTab");
const authForm = document.getElementById("authForm");
const authSubmit = document.getElementById("authSubmit");
const usernameInput = document.getElementById("usernameInput");
const passwordInput = document.getElementById("passwordInput");
const welcomeText = document.getElementById("welcomeText");

const soloButton = document.getElementById("soloButton");
const queueButton = document.getElementById("queueButton");
const cancelQueueButton = document.getElementById("cancelQueueButton");
const leaveGameButton = document.getElementById("leaveGameButton");
const logoutButton = document.getElementById("logoutButton");

const gameTypeLabel = document.getElementById("gameTypeLabel");
const sideLabel = document.getElementById("sideLabel");
const opponentLabel = document.getElementById("opponentLabel");
const newGameButton = document.getElementById("newGameButton");
const undoButton = document.getElementById("undoButton");
const acceptUndoButton = document.getElementById("acceptUndoButton");
const rejectUndoButton = document.getElementById("rejectUndoButton");

const pieceLabels = {
  rK: "帅",
  rA: "仕",
  rE: "相",
  rH: "马",
  rR: "车",
  rC: "炮",
  rP: "兵",
  bK: "将",
  bA: "士",
  bE: "象",
  bH: "马",
  bR: "车",
  bC: "炮",
  bP: "卒",
};

let appState = null;
let selected = null;
let legalMoves = [];
let busy = false;
let authMode = "login";
let pollHandle = null;

function setBusy(nextBusy) {
  busy = nextBusy;
  document.body.classList.toggle("busy", nextBusy);
}

function toggleHidden(element, hidden) {
  element.classList.toggle("hidden", hidden);
}

function cellKey(row, col) {
  return `${row}-${col}`;
}

function currentGame() {
  return appState?.game || null;
}

function gameSignature(game) {
  if (!game) {
    return "no-game";
  }
  return JSON.stringify({
    type: game.type,
    board: game.board,
    turn: game.turn,
    lastMove: game.lastMove,
    checkedSide: game.checkedSide,
    gameOver: game.gameOver,
    winner: game.winner,
    undoPending: game.undo?.pendingFrom || null,
  });
}

function createBoard() {
  boardElement.innerHTML = "";
  for (let row = 0; row < 10; row += 1) {
    for (let col = 0; col < 9; col += 1) {
      const cell = document.createElement("button");
      cell.type = "button";
      cell.className = "cell";
      cell.dataset.row = String(row);
      cell.dataset.col = String(col);
      cell.style.left = `${(col / 8) * 100}%`;
      cell.style.top = `${(row / 9) * 100}%`;
      cell.addEventListener("click", () => handleCellClick(row, col));
      boardElement.appendChild(cell);
    }
  }
}

function getCell(row, col) {
  return boardElement.querySelector(`.cell[data-row="${row}"][data-col="${col}"]`);
}

function clearSelection() {
  selected = null;
  legalMoves = [];
}

function isLegalTarget(row, col) {
  return legalMoves.some(([targetRow, targetCol]) => targetRow === row && targetCol === col);
}

function playerOwnsPiece(piece, side) {
  if (!piece) {
    return false;
  }
  return side === "red" ? piece.startsWith("r") : piece.startsWith("b");
}

function modeLabel(mode) {
  switch (mode) {
    case "solo":
      return "电脑对战";
    case "multiplayer":
      return "玩家对战";
    case "queue":
      return "匹配中";
    case "lobby":
      return "大厅";
    default:
      return "游客模式";
  }
}

function placeholderText() {
  if (!appState?.authenticated) {
    return "登录后即可开始下棋。";
  }
  if (appState.mode === "queue") {
    return "正在匹配玩家，请稍候...";
  }
  return "选择与电脑对战，或发起一场玩家匹配。";
}

function setAuthMode(nextMode) {
  authMode = nextMode;
  loginTab.classList.toggle("active", nextMode === "login");
  registerTab.classList.toggle("active", nextMode === "register");
  authSubmit.textContent = nextMode === "login" ? "登录" : "注册并登录";
  passwordInput.autocomplete = nextMode === "login" ? "current-password" : "new-password";
}

function renderBoard(game) {
  boardPlaceholderText.textContent = placeholderText();
  toggleHidden(boardPlaceholder, Boolean(game));

  for (let row = 0; row < 10; row += 1) {
    for (let col = 0; col < 9; col += 1) {
      const cell = getCell(row, col);
      const piece = game ? game.board[row][col] : null;
      const key = cellKey(row, col);
      const lastMoveFrom = game?.lastMove ? cellKey(game.lastMove.from[0], game.lastMove.from[1]) : null;
      const lastMoveTo = game?.lastMove ? cellKey(game.lastMove.to[0], game.lastMove.to[1]) : null;

      cell.classList.toggle("selected", Boolean(selected && selected[0] === row && selected[1] === col));
      cell.classList.toggle("legal", Boolean(game) && isLegalTarget(row, col));
      cell.classList.toggle("last-move", key === lastMoveFrom || key === lastMoveTo);
      cell.classList.toggle("has-piece", Boolean(piece));
      cell.innerHTML = "";

      if (!piece) {
        continue;
      }

      const token = document.createElement("span");
      token.className = `piece ${piece.startsWith("r") ? "red" : "black"}`;
      token.textContent = pieceLabels[piece];
      if ((game.checkedSide === "red" && piece === "rK") || (game.checkedSide === "black" && piece === "bK")) {
        token.classList.add("checked");
      }
      cell.appendChild(token);
    }
  }
}

function render() {
  const game = currentGame();

  userBadge.textContent = appState?.authenticated ? `用户：${appState.user}` : "未登录";
  modeBadge.textContent = modeLabel(appState?.mode);
  welcomeText.textContent = appState?.authenticated
    ? `欢迎，${appState.user}。你可以随时切换电脑对战和玩家匹配。`
    : "";

  toggleHidden(authCard, Boolean(appState?.authenticated));
  toggleHidden(lobbyCard, !appState?.authenticated);
  toggleHidden(gameCard, !game);

  toggleHidden(queueButton, appState?.mode === "queue");
  toggleHidden(cancelQueueButton, appState?.mode !== "queue");
  toggleHidden(leaveGameButton, !(game && game.type === "multiplayer" && game.gameOver));

  toggleHidden(newGameButton, !(game && game.type === "solo"));
  toggleHidden(undoButton, !(game && game.undo?.canRequest));
  toggleHidden(acceptUndoButton, !(game && game.undo?.waitingForYou));
  toggleHidden(rejectUndoButton, !(game && game.undo?.waitingForYou));

  if (game) {
    gameTypeLabel.textContent = game.type === "solo" ? "模式：电脑对战" : "模式：玩家对战";
    sideLabel.textContent = game.playerSide === "red" ? "你执红" : "你执黑";
    opponentLabel.textContent = `对手：${game.opponent}`;
  }

  statusText.textContent = appState?.status || "正在加载应用状态...";
  renderBoard(game);
}

async function fetchJson(url, options = {}) {
  const response = await fetch(url, {
    headers: {
      "Content-Type": "application/json",
    },
    credentials: "same-origin",
    ...options,
  });

  let payload;
  try {
    payload = await response.json();
  } catch {
    payload = { error: "服务器返回了无效响应。" };
  }

  if (!response.ok) {
    throw new Error(payload.error || "请求失败");
  }
  return payload;
}

function applyAppState(nextState, options = {}) {
  const previousSignature = gameSignature(currentGame());
  appState = nextState;
  const nextSignature = gameSignature(currentGame());
  const preserveSelection = options.preserveSelection === true;

  if (!preserveSelection || previousSignature !== nextSignature || !currentGame()?.yourTurn) {
    clearSelection();
  }

  render();
}

async function loadAppState(options = {}) {
  const payload = await fetchJson("/api/app-state");
  applyAppState(payload, options);
}

async function runAction(url, body = {}) {
  setBusy(true);
  try {
    const payload = await fetchJson(url, {
      method: "POST",
      body: JSON.stringify(body),
    });
    applyAppState(payload);
  } catch (error) {
    statusText.textContent = error.message;
  } finally {
    setBusy(false);
  }
}

async function selectPiece(row, col) {
  try {
    const payload = await fetchJson(`/api/legal-moves?row=${row}&col=${col}`);
    if (!payload.moves.length) {
      clearSelection();
    } else {
      selected = [row, col];
      legalMoves = payload.moves;
    }
    render();
  } catch (error) {
    statusText.textContent = error.message;
  }
}

async function submitMove(row, col) {
  if (!selected) {
    return;
  }

  setBusy(true);
  try {
    const payload = await fetchJson("/api/move", {
      method: "POST",
      body: JSON.stringify({
        from: selected,
        to: [row, col],
      }),
    });
    applyAppState(payload);
  } catch (error) {
    statusText.textContent = error.message;
  } finally {
    setBusy(false);
  }
}

async function handleCellClick(row, col) {
  const game = currentGame();
  if (!game || busy || !game.yourTurn || game.gameOver) {
    return;
  }

  const piece = game.board[row][col];

  if (selected && isLegalTarget(row, col)) {
    await submitMove(row, col);
    return;
  }

  if (playerOwnsPiece(piece, game.playerSide)) {
    if (selected && selected[0] === row && selected[1] === col) {
      clearSelection();
      render();
      return;
    }
    await selectPiece(row, col);
    return;
  }

  clearSelection();
  render();
}

function startPolling() {
  if (pollHandle !== null) {
    clearInterval(pollHandle);
  }

  pollHandle = window.setInterval(() => {
    if (busy || selected || document.hidden) {
      return;
    }
    loadAppState({ preserveSelection: true }).catch(() => {});
  }, 1800);
}

function bindEvents() {
  loginTab.addEventListener("click", () => setAuthMode("login"));
  registerTab.addEventListener("click", () => setAuthMode("register"));

  authForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    setBusy(true);
    try {
      const url = authMode === "login" ? "/api/login" : "/api/register";
      const payload = await fetchJson(url, {
        method: "POST",
        body: JSON.stringify({
          username: usernameInput.value.trim(),
          password: passwordInput.value,
        }),
      });
      passwordInput.value = "";
      applyAppState(payload);
    } catch (error) {
      statusText.textContent = error.message;
    } finally {
      setBusy(false);
    }
  });

  soloButton.addEventListener("click", () => runAction("/api/new-game"));
  queueButton.addEventListener("click", () => runAction("/api/match/join"));
  cancelQueueButton.addEventListener("click", () => runAction("/api/match/cancel"));
  leaveGameButton.addEventListener("click", () => runAction("/api/game/leave"));
  logoutButton.addEventListener("click", () => runAction("/api/logout"));

  newGameButton.addEventListener("click", () => runAction("/api/new-game"));
  undoButton.addEventListener("click", () => runAction("/api/undo/request"));
  acceptUndoButton.addEventListener("click", () => runAction("/api/undo/respond", { accept: true }));
  rejectUndoButton.addEventListener("click", () => runAction("/api/undo/respond", { accept: false }));
}

function init() {
  originLabel.textContent = window.location.origin;
  createBoard();
  setAuthMode("login");
  bindEvents();
  startPolling();
  loadAppState().catch((error) => {
    statusText.textContent = error.message;
  });
}

init();
