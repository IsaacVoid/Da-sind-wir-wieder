import { chooseLanguage, language, languages, text } from "./text.js";

const app = document.querySelector("#app");
const toasts = document.querySelector("#toasts");
const rulesPage = document.querySelector("#rules");
const popups = document.querySelector("#events");

let view = null; // The latest view from the server.
let socket = null;
let clockOffset = 0; // Server time minus this device's time, in seconds.
let selected = null; // Position of the open square, such as "3,4".
let asking = null; // Position the player tapped to go to and has not confirmed yet.
let lastLogId = null;
let lastPositions = null; // Where each player stood in the view before.
const trips = new Map(); // Seat number to the piece's journey on the board.
let connected = false;
let retryDelay = 500;

// --- Small helpers ---------------------------------------------------------

function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [name, value] of Object.entries(props)) {
    if (value == null || value === false) continue;
    if (name.startsWith("on")) node.addEventListener(name.slice(2), value);
    else if (name === "style") node.style.cssText = value;
    else node.setAttribute(name, value === true ? "" : value);
  }
  node.append(...children.flat(Infinity).filter((child) => child != null && child !== false));
  return node;
}

function icon(name, className = "icon") {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("class", className);
  svg.setAttribute("aria-hidden", "true");
  const use = document.createElementNS("http://www.w3.org/2000/svg", "use");
  use.setAttribute("href", `#${name}`);
  svg.append(use);
  return svg;
}

const drawing = (name) => el("img", { src: `icons/${name}.svg`, alt: "", decoding: "sync" });
// A one-color drawing in the color of the text around it.
const glyph = (name) => el("span", { class: "glyph", "aria-hidden": "true", style: `mask-image: url("icons/${name}.svg")` });

const PERK_ICON = { LUXURY_FINISHES: "LuxuryFinishes", IMPROVED_LOGISTICS: "ImprovedLogistics", SECURITY: "Security" };
const SABOTAGE_ICON = { DISRUPTION: "Disruption", DAMAGE: "Damage" };
const ONE_COLOR = [...Object.values(PERK_ICON), ...Object.values(SABOTAGE_ICON)];
const picture = (name) => (ONE_COLOR.includes(name) ? glyph(name) : drawing(name));

const send = (action, extra = {}) => socket?.send(JSON.stringify({ action, ...extra }));
const key = (position) => position.join(",");
const at = (square) => ({ x: square.position[0], y: square.position[1] });
const coordinates = ([x, y]) => `${text.column[x]}${y + 1}`;
const squareAt = (position) => view.game.squares.find((s) => key(s.position) === key(position));
const place = (square) => `${text.type[square.type]} ${coordinates(square.position)}`;
const signed = (amount) => (amount > 0 ? `+${amount}` : String(amount || 0));
const seatKey = (code) => `seat:${code}`;

function toast(message, kind = "") {
  const node = el("div", { class: `toast ${kind}` }, message);
  toasts.append(node);
  setTimeout(() => node.remove(), kind === "error" ? 4000 : 9000);
}

// --- Connection ------------------------------------------------------------

function connect(code) {
  const token = localStorage.getItem(seatKey(code));
  if (!token) return renderHome(code);
  history.replaceState(null, "", `?room=${code}`);
  const scheme = location.protocol === "https:" ? "wss" : "ws";
  socket = new WebSocket(`${scheme}://${location.host}/api/rooms/${code}/play`);
  let finished = false;
  socket.onopen = () => socket.send(token);
  socket.onmessage = ({ data }) => {
    const message = JSON.parse(data);
    if (message.error === "unknown_player" || message.error === "room_not_found") {
      finished = true;
      localStorage.removeItem(seatKey(code));
      history.replaceState(null, "", location.pathname);
      view = null;
      renderHome();
      toast(text.errors[message.error], "error");
    } else if (message.error) {
      toast(text.errors[message.error] ?? text.errors.other, "error");
    } else {
      connected = true;
      retryDelay = 500;
      clockOffset = message.now - Date.now() / 1000;
      const firstView = !view;
      view = message.view;
      planTrips();
      announceNews();
      planRoll(firstView);
      render();
    }
  };
  socket.onclose = () => {
    if (finished) return;
    connected = false;
    if (view) render();
    setTimeout(() => connect(code), retryDelay);
    retryDelay = Math.min(retryDelay * 2, 5000);
  };
}

async function takeSeat(path, name) {
  let response, body;
  try {
    response = await fetch(path, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ name }),
    });
    body = await response.json();
  } catch {
    return toast(text.errors.network, "error");
  }
  if (!response.ok) return toast(text.errors[body.detail] ?? text.errors.other, "error");
  localStorage.setItem(seatKey(body.code), body.token);
  localStorage.setItem("name", name);
  connect(body.code);
}

function announceNews() {
  const log = view.game?.log;
  if (!log) return;
  if (lastLogId !== null) {
    for (const entry of log) {
      if (entry.id > lastLogId && ["DEBT", "OUT"].includes(entry.kind)) {
        toast([newsIcon(entry), describe(entry)], `news ${entry.kind.toLowerCase()}`);
      }
    }
    // A phone waking up skips the older ones it missed.
    announceEvents(log.filter(({ id, kind }) => id > lastLogId && ["EVENT", "SABOTAGE"].includes(kind)).slice(-view.max_news));
    // Only the newest, so that a phone waking up does not replay every payment it missed.
    const payment = log.findLast(({ id, kind, amount }) => id > lastLogId && ["RENT", "RIDE"].includes(kind) && amount > 0);
    if (payment) setTimeout(showPayment, trips.get(payment.player)?.duration ?? 0, payment);
  }
  lastLogId = log.at(-1)?.id ?? -1;
}

// --- Random events and sabotage news ---------------------------------------

const eventQueue = [];
let eventTimer = null; // Runs while a popup is open or about to open.

function announceEvents(entries) {
  eventQueue.push(...entries);
  // A roll sets off random events, so the dice land first.
  const wait = entries[0]?.kind === "EVENT" ? ROLL_MS[1] : 0;
  if (entries.length && !eventTimer) eventTimer = setTimeout(nextEvent, wait);
}

// Every player sees the same version, so it depends only on what all of them know.
const pickVersion = (versions, { round, player, position }) =>
  versions[(round + (player ?? -1) + 1 + (position ? position[0] + position[1] : 0)) % versions.length];

function nextEvent() {
  clearTimeout(eventTimer);
  eventTimer = null;
  popups.replaceChildren();
  if (!view?.game) eventQueue.length = 0;
  const entry = eventQueue.shift();
  if (!entry) return;
  const duration = view.news_seconds * 1000; // The server stops the clock for as long.
  eventTimer = setTimeout(nextEvent, duration);
  const { rules } = view.game;
  const sabotage = entry.kind === "SABOTAGE";
  const details = named(entry);
  const { title, message } = pickVersion(sabotage ? text.sabotageNews[entry.detail] : text.eventNews[entry.event], entry);
  // The rules page covers everything outside it.
  (rulesPage.open ? rulesPage : document.body).append(popups);
  popups.append(
    el("div", { class: sabotage ? "event-popup sabotage" : "event-popup", onclick: nextEvent },
      el("p", { class: "label" }, sabotage ? text.breakingNews : text.eventFor(details)),
      newsIcon(entry),
      el("h2", {}, title),
      el("p", {}, sabotage ? message(details) : message),
      el("p", { class: "effect" }, sabotage ? text.sabotageResult[entry.detail](details) : text.event[entry.event](entry.detail, rules)),
      sabotage && el("p", {}, text.sabotageCulprit(details, rules)),
      el("button", { type: "button" }, text.handbook.close),
      el("span", { class: "time-left", style: `animation-duration: ${duration}ms` }),
    ),
  );
}

rulesPage.addEventListener("close", () => document.body.append(popups));

// --- Moving pieces ---------------------------------------------------------

const HOP_MS = 240; // For each square.
const RIDE_MS = 800; // For a whole terminal ride.

const center = (node, board) => {
  const [a, b] = [node.getBoundingClientRect(), board.getBoundingClientRect()];
  return { x: a.left - b.left + a.width / 2, y: a.top - b.top + a.height / 2, width: a.width };
};

// Runs before the new view is drawn, while the pieces are still on their old squares.
function planTrips() {
  const game = view.game;
  const board = app.querySelector(".board");
  if (board && lastPositions) {
    game?.players.forEach(({ position, out }, seat) => {
      const from = lastPositions[seat];
      const piece = board.querySelector(`.square .p${seat}`);
      if (out || !piece || key(from) === key(position)) return;
      const last = game.log.findLast((entry) => entry.player === seat && ["MOVE", "RIDE"].includes(entry.kind));
      const ride = last?.kind === "RIDE";
      trips.set(seat, {
        start: performance.now(),
        from: center(piece, board),
        squares: ride ? [position] : walk(from, position),
        duration: ride ? RIDE_MS : HOP_MS * (Math.abs(position[0] - from[0]) + Math.abs(position[1] - from[1])),
      });
    });
  }
  lastPositions = game?.players.map((player) => player.position) ?? null;
}

// Every square on the way: first sideways, then up or down.
function walk([x, y], [toX, toY]) {
  const squares = [];
  while (x !== toX) squares.push([(x += Math.sign(toX - x)), y]);
  while (y !== toY) squares.push([x, (y += Math.sign(toY - y))]);
  return squares;
}

// Every render draws a new board, so a journey continues from the time it started.
function showTrips() {
  const board = app.querySelector(".board");
  if (!board || matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  for (const [seat, trip] of trips) {
    const elapsed = performance.now() - trip.start;
    const piece = board.querySelector(`.square .p${seat}`);
    if (!piece || elapsed >= trip.duration) {
      trips.delete(seat);
      continue;
    }
    const end = center(piece, board);
    const stops = [
      trip.from,
      ...trip.squares.slice(0, -1).map((at) => center(board.querySelector(`[data-focus="square-${key(at)}"]`), board)),
      end,
    ];
    const size = Math.max(trip.from.width, end.width);
    const frame = ({ x, y, width }, easing) => ({ transform: `translate(${x}px, ${y}px) translate(-50%, -50%) scale(${width / size})`, easing });
    const frames = stops.flatMap((stop, i) => {
      const width = i > 0 && i < stops.length - 1 ? size : stop.width;
      const here = frame({ ...stop, width }, "ease-in");
      const next = stops[i + 1];
      // The piece grows halfway to each square, like a small hop.
      return next ? [here, frame({ x: (stop.x + next.x) / 2, y: (stop.y + next.y) / 2, width: size * 1.2 }, "ease-out")] : [here];
    });
    const moving = piece.cloneNode(true);
    moving.classList.add("moving");
    moving.style.width = `${size}px`;
    board.append(moving);
    piece.style.visibility = "hidden";
    const animation = moving.animate(frames, { duration: trip.duration, fill: "both" });
    animation.currentTime = elapsed;
    animation.onfinish = () => {
      moving.remove();
      piece.style.visibility = "";
    };
  }
}

// --- Payments --------------------------------------------------------------

const PAYMENT_MS = 1000;

// A coin flies to the owner's name once the piece has arrived. It starts at your credits
// when you pay, and at the payer's name when a rival does. It lives outside the page that
// each render replaces.
function showPayment({ player, position }) {
  const owner = view?.game && squareAt(position).owner;
  if (owner == null || matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  const name = (seat) => app.querySelector(`.players li:nth-child(${seat + 1}) .token`);
  const from = player === view.game.you ? app.querySelector(".credits .glyph") : name(player);
  const to = name(owner);
  if (!from || !to) return;
  // On a phone the credits can be off screen, so the coin comes in from that edge.
  const inside = (value, size) => Math.min(Math.max(value, 16), size - 16);
  const [a, b] = [from, to].map((node) => {
    const { left, top, width, height } = node.getBoundingClientRect();
    return { x: inside(left + width / 2, innerWidth), y: inside(top + height / 2, innerHeight) };
  });
  const coin = el("span", { class: "coin", "aria-hidden": "true" }, glyph("Credits"));
  const frame = ({ x, y }, scale, more) => ({ transform: `translate(${x}px, ${y}px) translate(-50%, -50%) scale(${scale})`, ...more });
  document.body.append(coin);
  coin.animate(
    [
      frame(a, 0.6, { opacity: 0, easing: "ease-out" }),
      frame(a, 1.2, { opacity: 1, offset: 0.15, easing: "ease-in" }),
      // It dips on the way, so it also shows between two names on the same line.
      frame({ x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 + 30 }, 1.4, { offset: 0.5, easing: "ease-out" }),
      frame(b, 1, { opacity: 1, offset: 0.88 }),
      frame(b, 0.4, { opacity: 0 }),
    ],
    { duration: PAYMENT_MS, fill: "both" },
  ).onfinish = () => coin.remove();
}

// --- Rolling dice ----------------------------------------------------------

const ROLL_MS = [900, 1150]; // The second die lands a little later.
let lastRoll = null; // Whose dice were last on screen, and in which round.
let rollStart = -Infinity;

// The page that opens in the middle of a turn shows its dice at rest.
function planRoll(firstView) {
  const game = view.game;
  if (!game || !["MOVE", "MANAGE"].includes(game.phase)) return;
  const roll = `${game.round},${game.current_player}`;
  if (roll !== lastRoll && !firstView) rollStart = performance.now();
  lastRoll = roll;
}

// Like the pieces, dice drawn again halfway continue from where they were.
function showRoll() {
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  app.querySelectorAll(".dice > span").forEach((die, i) => {
    const elapsed = performance.now() - rollStart;
    if (elapsed >= ROLL_MS[i]) return;
    const value = die.textContent;
    const [a, b] = ["1", "2", "3"].filter((n) => n !== value);
    // The sides in order: front, back, right, left, top, bottom.
    const cube = el("span", { class: "cube" }, [value, value, a, a, b, b].map((n) => el("i", {}, n)));
    die.classList.add("rolling");
    die.replaceChildren(cube);
    const turn = i ? -1 : 1;
    const animation = cube.animate(
      [
        { transform: `translate(0, 0) scale(1) rotateX(${turn * 720}deg) rotateY(450deg)`, easing: "ease-out" },
        { transform: `translate(${i ? 65 : 15}%, -20%) scale(1.3) rotateX(${turn * 330}deg) rotateY(200deg)`, offset: 0.45, easing: "ease-in" },
        { transform: `translate(0, 0) scale(1) rotateX(${turn * 70}deg) rotateY(40deg)`, offset: 0.8, easing: "ease-out" },
        { transform: "translate(0, 0) scale(1) rotateX(0deg) rotateY(0deg)" },
      ],
      { duration: ROLL_MS[i], fill: "both" },
    );
    animation.currentTime = elapsed;
    animation.onfinish = () => {
      die.classList.remove("rolling");
      die.replaceChildren(value);
    };
  });
}

// --- Rules -----------------------------------------------------------------

const rulesButton = () =>
  el("button", { type: "button", class: "open-rules", onclick: openRules, "data-focus": "rules" }, text.handbook.title);

async function openRules() {
  let rules;
  try {
    const response = await fetch("/api/rules");
    if (!response.ok) throw new Error(response.status);
    rules = await response.json();
  } catch {
    return toast(text.errors.network, "error");
  }
  const draw = (part) => {
    if (typeof part === "string") return el("p", {}, part);
    if (Array.isArray(part)) return el("ul", {}, part.map((item) => el("li", {}, item)));
    if (part.icons) return el("ul", { class: "pictured" }, part.icons.map(([name, item]) => el("li", { class: "news" }, picture(name), el("span", {}, item))));
    return rulesTable[part.table](rules);
  };
  rulesPage.replaceChildren(
    el(
      "div",
      { class: "rules-bar" },
      el("h2", { id: "rules-title" }, text.handbook.title),
      el("strong", { id: "rules-turn", role: "status" }),
      el("button", { type: "button", onclick: () => rulesPage.close() }, text.handbook.close),
    ),
    el("div", { class: "rules-text" }, text.handbook.sections(rules).map(({ title, parts }) =>
      el("section", {}, el("h3", {}, title), parts.map(draw)),
    )),
  );
  updateRulesTurn();
  if (!rulesPage.open) rulesPage.showModal();
  rulesPage.scrollTop = 0;
}

// The open page covers the game, so it says when the player has to go back.
function updateRulesTurn() {
  const note = rulesPage.querySelector("#rules-turn");
  if (note) note.textContent = view?.game?.your_turn && view.game.phase !== "GAME_OVER" ? text.handbook.yourTurn : "";
}

const table = (head, rows) =>
  el("table", {},
    el("thead", {}, el("tr", {}, head.map((cell) => el("th", { scope: "col" }, cell)))),
    el("tbody", {}, rows.map(([name, ...cells]) =>
      el("tr", {}, el("th", { scope: "row" }, name), cells.map((cell) => el("td", {}, String(cell)))),
    )),
  );

const landName = (type) => el("span", { class: `land ${type}` }, icon(type), el("span", {}, text.type[type]));

const rulesTable = {
  residentialRents: ({ residential_rents }) =>
    table(
      ["", ...[1, 2, 3].map((n) => el("span", { role: "img", "aria-label": text.tier(n) }, "•".repeat(n)))],
      residential_rents.map((rents, houses) => [
        el("span", { class: "news" }, houses === 5 ? [drawing("Hotel"), text.building.Hotel] : text.handbook.houses(houses)),
        ...rents,
      ]),
    ),
  prices: ({ land }) =>
    table(
      ["", text.handbook.squares, ...[1, 2, 3].map((n) => el("span", { role: "img", "aria-label": text.tier(n) }, "•".repeat(n)))],
      Object.entries(land).map(([type, { squares, prices }]) => [landName(type), squares, ...prices]),
    ),
  buildings: ({ land, buildings }) => {
    const types = Object.keys(land).filter((type) => Object.keys(land[type].build_costs).length);
    return el("div", { class: "icon-heads" }, table(
      ["", ...types.map(landName)],
      Object.keys(buildings).filter((b) => buildings[b].size === 1).map((b) => [el("span", { class: "news" }, drawing(b), text.building[b]), ...types.map((type) => land[type].build_costs[b])]),
    ));
  },
  sabotage: ({ security_protection, caught_percent, repair_percent }) =>
    table(
      ["", ...["DISRUPTION", "DAMAGE"].map((kind) => [glyph(SABOTAGE_ICON[kind]), " ", text.sabotageKind[kind]]), text.handbook.caught],
      security_protection.map((protection, level) => [
        level ? `${text.perk.SECURITY} ${level}` : text.handbook.withoutSecurity,
        `-${100 - protection}%`,
        `${(repair_percent * (100 - protection)) / 100}%`,
        `${caught_percent[level]}%`,
      ]),
    ),
};

rulesPage.addEventListener("click", (event) => {
  if (event.target === rulesPage) rulesPage.close();
});

// --- Screens ---------------------------------------------------------------

function render() {
  const focused = document.activeElement?.dataset?.focus;
  app.replaceChildren(view.game ? gameScreen() : lobbyScreen());
  if (!connected) app.prepend(el("p", { class: "banner", role: "alert" }, text.reconnecting));
  if (focused) app.querySelector(`[data-focus="${CSS.escape(focused)}"]`)?.focus({ preventScroll: true });
  updateClock();
  updateRulesTurn();
  showTrips();
  showRoll();
}

function renderHome(code = "", typed = {}) {
  const name = () => app.querySelector("#name").value;
  const join = (event) => {
    event.preventDefault();
    takeSeat(`/api/rooms/${encodeURIComponent(app.querySelector("#code").value.trim())}/players`, name());
  };
  app.replaceChildren(
    el(
      "section",
      { class: "home" },
      el("h1", {}, text.title),
      el("p", { class: "tagline" }, text.tagline),
      el(
        "form",
        { class: "card", onsubmit: join },
        el("label", { for: "name" }, text.yourName),
        el("input", { id: "name", maxlength: 16, required: true, autocomplete: "nickname", value: typed.name ?? localStorage.getItem("name") ?? "" }),
        el("div", { class: code ? "" : "choices" },
          !code && el("div", {},
            el("p", { class: "hint" }, text.createHint),
            el("button", {
              type: "button",
              class: "primary",
              onclick: () => app.querySelector("#name").reportValidity() && takeSeat("/api/rooms", name()),
            }, text.createRoom),
          ),
          el("div", {},
            el("label", { for: "code" }, text.roomCode),
            el("input", { id: "code", class: "code", maxlength: 5, minlength: 5, required: true, autocomplete: "off", autocapitalize: "characters", value: typed.code ?? code }),
            el("button", { class: code ? "primary" : "" }, text.joinRoom),
          ),
        ),
      ),
      rulesButton(),
      settings(() => renderHome(code, { name: name(), code: app.querySelector("#code").value })),
    ),
  );
}

function settings(redraw) {
  return el(
    "div",
    { class: "settings" },
    languages.map(({ code, name }) =>
      el("button", {
        type: "button",
        lang: code,
        "aria-pressed": String(code === language),
        "data-focus": `language-${code}`,
        onclick: () => {
          chooseLanguage(code);
          redraw();
        },
      }, name),
    ),
    el("button", {
      type: "button",
      "data-focus": "theme",
      onclick: () => {
        const dark = document.documentElement.dataset.theme === "dark";
        localStorage.setItem("theme", dark ? "light" : "dark");
        applyTheme(); // Defined in index.html.
      },
      // The stylesheet shows the one that fits the current theme.
    }, el("span", { class: "to-dark" }, text.darkMode), el("span", { class: "to-light" }, text.lightMode)),
  );
}

function lobbyScreen() {
  const link = `${location.origin}${location.pathname}?room=${view.code}`;
  const share = async () => {
    try {
      if (navigator.share) await navigator.share({ title: text.title, url: link });
      else {
        await navigator.clipboard.writeText(link);
        toast(text.copied);
      }
    } catch {
      // The player closed the share sheet.
    }
  };
  const seats = Array.from({ length: view.max_players }, (_, i) => view.seats[i]);
  return el(
    "section",
    { class: "home" },
    el("h1", {}, text.waiting),
    el(
      "div",
      { class: "card" },
      el("p", { class: "label" }, text.roomCode),
      el("p", { class: "big-code" }, view.code),
      el("p", {}, text.invite),
      el("button", { onclick: share, "data-focus": "share" }, text.share),
      el("ul", { class: "seats" }, seats.map((seat, i) =>
        seat
          ? el("li", {}, token(i), el("span", {}, seat.name), note(i, seat))
          : el("li", { class: "empty" }, el("span", { class: "token" }), text.emptySeat),
      )),
      piecePicker(),
      view.seats.length < 3 && el("p", { class: "hint" }, text.needPlayers),
      view.you === 0
        ? el("button", { class: "primary", disabled: !view.can_start, onclick: () => send("start"), "data-focus": "start" }, text.start)
        : el("p", { class: "hint" }, text.waitForHost(view.seats[0].name)),
      el("button", { class: "quiet", onclick: () => send("leave"), "data-focus": "leave" }, text.leave),
    ),
    rulesButton(),
    settings(render),
  );
}

function piecePicker() {
  return el("div", { role: "group", "aria-labelledby": "pieces-title" },
    el("h3", { id: "pieces-title" }, text.choosePiece),
    el("div", { class: "pieces" }, view.pieces.map((piece) => {
      const owner = view.seats.findIndex((seat) => seat.piece === piece);
      const mine = owner === view.you;
      const name = owner < 0 || mine ? text.piece[piece] : `${text.piece[piece]}, ${view.seats[owner].name}`;
      return el("button", {
        type: "button",
        class: owner < 0 ? "" : `p${owner}`,
        title: name,
        "aria-label": name,
        "aria-pressed": String(mine),
        disabled: owner >= 0 && !mine,
        onclick: () => mine || send("choose_piece", { piece }),
        "data-focus": `piece-${piece}`,
      }, glyph(piece));
    })),
  );
}

function note(index, seat) {
  const words = [index === view.you && text.you, !seat.connected && text.offline].filter(Boolean);
  return words.length ? el("span", { class: "note" }, `(${words.join(", ")})`) : null;
}

const token = (index) => el("span", { class: `token p${index}`, "aria-hidden": "true" }, drawing(view.seats[index].piece));

function gameScreen() {
  const game = view.game;
  return el(
    "div",
    { class: "game" },
    el(
      "header",
      {},
      el("strong", {}, text.round(game.round)),
      el("span", {}, text.nextTax(game.tax_round, game.tax_round === game.round)),
      el("span", { id: "clock", role: "timer" }),
    ),
    el("div", { class: "top" }, playersStrip(), rulesButton()),
    boardView(),
    el("section", { class: "panel" }, statusCard(), selected ? squareCard(squareAt(selected.split(","))) : el("p", { class: "hint card" }, text.selectSquare)),
    el("section", { class: "side" }, privateCard(), logCard(), settings(render)),
  );
}

function playersStrip() {
  const { players, current_player, phase } = view.game;
  return el("ul", { class: "players" }, players.map((player, i) =>
    el(
      "li",
      { class: `${player.out ? "out" : ""} ${i === current_player && phase !== "GAME_OVER" ? "current" : ""}` },
      token(i),
      el("span", { class: "name" }, player.name),
      note(i, view.seats[i]),
    ),
  ));
}

const buildingName = (square, i) =>
  text.building[square.buildings[i]] + (square.construction[i] ? ` (${text.readyIn(square.construction[i])})` : "");

function boardView() {
  const game = view.game;
  const reachable = new Set([...game.destinations, ...game.ride_destinations].map(key));
  const squares = [...game.squares].sort((a, b) => a.position[1] - b.position[1] || a.position[0] - b.position[0]);
  return el("div", { class: reachable.size ? "board choosing" : "board" }, squares.map((square) => {
    const id = key(square.position);
    const here = game.players.map((p, i) => [p, i]).filter(([p]) => !p.out && key(p.position) === id);
    const label = [
      place(square),
      text.tier(square.tier),
      square.owner !== null && `${text.owner}: ${game.players[square.owner].name}`,
      square.mortgaged && text.mortgaged,
      ...square.buildings.map((b, i) => buildingName(square, i)),
      ...here.map(([p]) => p.name),
    ].filter(Boolean).join(", ");
    return el(
      "button",
      {
        class: [
          "square",
          square.type,
          square.owner !== null && `owned o${square.owner}`,
          reachable.has(id) && "reachable",
          selected === id && "selected",
          square.disrupted_rounds && "disrupted",
          square.mortgaged && "mortgaged",
        ].filter(Boolean).join(" "),
        "aria-label": label,
        "aria-pressed": String(selected === id),
        "data-focus": `square-${id}`,
        onclick: () => {
          asking = reachable.has(id) && asking !== id ? id : null;
          selected = selected === id && !asking ? null : id;
          render();
        },
      },
      el("span", { class: "head" }, icon(square.type), el("span", { class: "tier" }, "•".repeat(square.tier))),
      el("span", { class: "tokens" }, here.map(([, i]) => token(i))),
      el("span", { class: "buildings" }, square.buildings.map((b, i) => {
        const image = drawing(square.construction[i] ? "Construction" : b);
        if (game.rules.buildings[b].size > 1) image.className = "big";
        return image;
      })),
      square.disrupted_rounds > 0 && el("span", { class: "smoke" }, glyph("Smoke")),
    );
  }));
}

function statusCard() {
  const game = view.game;
  const me = game.players[game.you];
  const current = game.players[game.current_player];
  if (game.phase === "GAME_OVER") {
    const winner = game.winner;
    return el(
      "div",
      { class: "card status over" },
      el("h2", {}, winner === null ? text.nobodyWins : winner === game.you ? text.youWin : text.wins(game.players[winner].name)),
      el("a", { class: "button primary", href: location.pathname }, text.newRoom),
    );
  }
  const dice = game.dice && game.phase !== "ROLL" && el("span", { class: "dice", role: "img", "aria-label": game.dice.join(", ") }, game.dice.map((n) => el("span", {}, String(n))));
  if (!game.your_turn) {
    return el(
      "div",
      { class: "card status" },
      el("p", {}, el("strong", {}, current.name), ` ${text.otherTurn[game.phase]}`, dice),
      me.out && el("p", { class: "hint" }, text.youAreOut),
    );
  }
  const question = moveQuestion(dice);
  if (question) return question;
  return el(
    "div",
    { class: "card status mine" },
    el("p", {}, el("strong", {}, text.yourTurn[game.phase]), dice),
    game.phase === "ROLL" && game.ride_destinations.length > 0 && el("p", { class: "hint" }, text.rideHint),
    game.phase === "MOVE" && el("p", { class: "hint" }, text.moveHint),
    game.phase === "ROLL" && el("button", { class: "primary", onclick: () => send("roll"), "data-focus": "main" }, text.roll),
    game.phase === "MANAGE" && el("button", { class: "primary", onclick: () => send("end_turn"), "data-focus": "main" }, text.endTurn),
  );
}

// Asks before moving or riding to the tapped square, and says what landing there costs.
function moveQuestion(dice) {
  const game = view.game;
  const has = (squares) => squares.some((position) => key(position) === asking);
  const riding = has(game.ride_destinations);
  if (!riding && !has(game.destinations)) {
    asking = null;
    return null;
  }
  const square = squareAt(asking.split(","));
  const owner = square.owner === null ? null : game.players[square.owner].name;
  const owed = owner === null || square.owner === game.you ? 0 : square.rent;
  const broke = owed > game.private.credits;
  const out = owed > game.private.credits + game.private.collateral;
  return el(
    "div",
    { class: "card status mine", role: "group", "aria-labelledby": "question" },
    el("p", {}, el("strong", { id: "question" }, (riding ? text.askRide : text.askMove)(place(square))), dice),
    el("p", { class: "hint" },
      owner === null ? text.landFree(square.price) : square.owner === game.you ? text.landYours : text.landRival(owner, owed)),
    broke && el("p", { class: "warning" }, riding ? text.cannotRide : out ? text.cannotPay : text.debtAhead(game.private.credits)),
    el("div", { class: "answers" },
      el("button", {
        onclick: () => {
          asking = selected = null;
          render();
        },
        "data-focus": "cancel",
      }, text.cancel),
      el("button", {
        class: "primary",
        disabled: riding && broke,
        onclick: () => send(riding ? "ride" : "move", at(square)),
        "data-focus": "confirm",
      }, text.confirm),
    ),
  );
}

function privateCard() {
  const { private: mine, rules, players, you, phase } = view.game;
  const chips = [
    ...Object.entries(mine.vouchers).map(([kind, count]) => [drawing("Voucher"), text.voucherOff(rules.voucher_percent, text.voucher[kind], count)]),
    ...Object.entries(mine.boosts).map(([type, rounds]) => [drawing("IncomeBoost"), text.boost(rules.boost_percent, text.type[type], rounds)]),
  ];
  return el(
    "div",
    { class: "card" },
    el("p", { class: "label" }, text.onlyYou),
    facts([
      [text.credits, el("strong", { class: "credits" }, glyph("Credits"), String(mine.credits))],
      [text.income, signed(mine.income)],
      mine.mall_fees_earned > 0 && [text.mallFeesEarned, signed(mine.mall_fees_earned)],
      mine.mall_fees_due > 0 && [text.mallFeesDue, signed(-mine.mall_fees_due)],
      [text.tax(rules.property_tax_percent), mine.higher_tax ? [drawing("HigherTax"), `${signed(-mine.tax)} (${text.higher})`] : signed(-mine.tax)],
    ]),
    chips.length > 0 && el("ul", { class: "chips" }, chips.map((chip) => el("li", {}, chip))),
    !players[you].out && phase !== "GAME_OVER" &&
      el("button", { class: "quiet", onclick: () => confirm(text.confirmLeave) && send("leave"), "data-focus": "leave" }, text.leave),
  );
}

const facts = (rows) =>
  el("dl", {}, rows.filter(Boolean).map(([name, value]) => el("div", {}, el("dt", {}, name), el("dd", {}, value))));

function squareCard(square) {
  const game = view.game;
  const { credits, sabotages_left, sabotage_costs } = game.private;
  const id = key(square.position);
  const canManage = game.your_turn && ["MOVE", "MANAGE"].includes(game.phase);
  const yours = square.owner === game.you;
  const free = square.owner === null;
  const standingHere = key(game.players[game.you].position) === id;
  const option = (focus, picture, name, effect, cost, onclick) =>
    el(
      "button",
      { class: "option", disabled: !canManage || cost > credits, onclick, "data-focus": focus },
      picture,
      el("span", {}, el("strong", {}, name), el("small", {}, effect)),
      el("span", { class: "cost" }, glyph("Credits"), String(cost)),
    );
  const builds = Object.entries(square.build_costs ?? {});
  const names = square.buildings.map((_, i) => buildingName(square, i));
  const canBuild = game.round >= game.rules.build_first_round;
  return el(
    "div",
    { class: `card details ${square.type}` },
    el("h2", {}, icon(square.type), place(square), el("small", {}, text.tier(square.tier))),
    game.your_turn && game.phase === "MANAGE" && free && standingHere &&
      el("button", { class: "primary", disabled: square.price > credits, onclick: () => send("buy"), "data-focus": "buy" }, text.buy(square.price)),
    square.disrupted_rounds > 0 && el("p", { class: "warning news" }, glyph("Smoke"), text.disrupted(square.disrupted_rounds)),
    square.mortgaged && el("p", { class: "warning" }, text.mortgagedNote),
    square.redeem_cost && el("button", {
      class: "primary",
      disabled: !canManage || square.redeem_cost > credits,
      onclick: () => send("redeem", at(square)),
      "data-focus": "redeem",
    }, text.redeem(square.redeem_cost)),
    facts([
      [text.owner, free ? text.nobody : game.players[square.owner].name],
      free && [text.price, String(square.price)],
      [text.landIncome, `+${square.mortgaged ? 0 : square.land_income}`],
      !free && [square.type === "TransportTerminal" ? text.fare : text.rent, String(square.rent)],
      square.buildings.length > 0 && [
        text.buildings(square.buildings.reduce((sum, b) => sum + game.rules.buildings[b].size, 0), game.rules.max_buildings),
        [...new Set(names)].map((name) => `${name} ×${names.filter((x) => x === name).length}`).join(", "),
      ],
      Object.keys(square.perks).length > 0 && [
        text.perks,
        Object.entries(square.perks).map(([p, level]) =>
          el("span", { class: "perk" }, glyph(PERK_ICON[p]), text.perk[p] + (p === "SECURITY" ? ` ${text.level(level)}` : ""))),
      ],
    ]),
    text.typeHint[square.type] && el("p", { class: "hint" }, text.typeHint[square.type]),
    free && builds.length > 0 && [
      el("h3", {}, text.costsHere),
      facts(builds.map(([b, cost]) => [text.building[b], String(cost)])),
    ],
    yours && builds.length > 0 && [
      el("h3", {}, text.buildHere),
      !canBuild && el("p", { class: "hint" }, text.buildLater(game.rules.build_first_round)),
      // Bigger buildings explain what happens meanwhile themselves.
      canBuild && builds.some(([b]) => game.rules.buildings[b].size === 1) && el("p", { class: "hint" }, text.buildTime),
      canBuild && builds.map(([b, cost]) =>
        option(`build-${b}`, drawing(b), text.building[b], `${text.buildingEffect[b](game.rules.buildings[b], square.rent_once_built[b])} (${text.readyIn(game.rules.buildings[b].rounds)})`, cost, () => send("build", { ...at(square), building: b })),
      ),
    ],
    yours && Object.keys(square.perk_costs).length > 0 && [
      el("h3", {}, text.perks),
      Object.entries(square.perk_costs).map(([p, cost]) =>
        option(`perk-${p}`, glyph(PERK_ICON[p]), text.perk[p], text.perkEffect[p], cost, () => send("perk", { ...at(square), perk: p })),
      ),
    ],
    yours && canManage && !square.mortgaged && el("button", {
      class: "quiet",
      "data-focus": "sell",
      onclick: () => confirm(text.confirmSell(square.resale_value)) && send("sell", at(square)),
    }, text.sell(square.resale_value)),
    !free && !yours && square.buildings.length > 0 && !game.players[game.you].out && game.phase !== "GAME_OVER" && [
      el("h3", {}, text.sabotage, canManage && game.round >= game.rules.sabotage_first_round && el("small", {}, text.sabotageLeft(sabotages_left))),
      game.round < game.rules.sabotage_first_round
        ? el("p", { class: "hint" }, text.sabotageLater(game.rules.sabotage_first_round))
        : [
            canManage && sabotages_left > 0 && ["DISRUPTION", "DAMAGE"].map((kind) =>
              option(`sabotage-${kind}`, glyph(SABOTAGE_ICON[kind]), text.sabotageKind[kind], text.sabotageEffect[kind](game.rules), sabotage_costs[kind], () => {
                send("sabotage", { ...at(square), kind });
                toast(text.sabotageOrdered);
              }),
            ),
            el("p", { class: "hint" }, text.sabotageRisk(game.rules.sabotage_fine)),
          ],
    ],
  );
}

function newsIcon({ kind, event, detail }) {
  if (kind === "EVENT") return drawing(event);
  if (kind === "SABOTAGE") return glyph(SABOTAGE_ICON[detail]);
  if (kind === "PERK") return glyph(PERK_ICON[detail]);
  if (kind === "MALL_FEE") return drawing("Mall");
  return null;
}

// The entry with names in place of the numbers of players and squares.
function named(entry) {
  const nameOf = (index) => (index == null ? null : view.game.players[index].name);
  return {
    ...entry,
    who: nameOf(entry.player),
    where: entry.position && place(squareAt(entry.position)),
    culprit: nameOf(entry.culprit),
    yours: entry.player === view.game.you,
  };
}

const describe = (entry) => text.log[entry.kind](named(entry), view.game.rules);

function logCard() {
  const entries = [...view.game.log].reverse();
  let round = null;
  const rows = [];
  for (const entry of entries) {
    if (entry.round !== round) {
      round = entry.round;
      rows.push(el("li", { class: "round" }, text.round(round)));
    }
    rows.push(el("li", { class: `news ${entry.kind.toLowerCase()}` }, newsIcon(entry), describe(entry)));
  }
  return el(
    "div",
    { class: "card log" },
    el("h2", {}, text.logTitle),
    rows.length ? el("ol", {}, rows) : el("p", { class: "hint" }, text.logEmpty),
  );
}

function updateClock() {
  const clock = document.querySelector("#clock");
  if (!clock) return;
  const now = Date.now() / 1000 + clockOffset;
  const paused = Boolean(view?.deadline) && now < view.paused_until;
  const left = view?.deadline ? Math.max(0, Math.ceil(view.deadline - (paused ? view.paused_until : now))) : null;
  clock.textContent = left === null ? "" : `${Math.floor(left / 60)}:${String(left % 60).padStart(2, "0")}`;
  clock.classList.toggle("paused", paused);
  clock.classList.toggle("urgent", left !== null && left <= 15);
}

setInterval(updateClock, 500);

const code = new URLSearchParams(location.search).get("room")?.toUpperCase();
if (code) connect(code);
else renderHome();
