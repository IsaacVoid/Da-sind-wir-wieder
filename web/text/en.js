// Every word the players read. Keep es.js in step with it.

const text = {
  title: "Da sind wir wieder",
  tagline: "Buy, build and sabotage your way to being the last one standing.",
  yourName: "Your name",
  roomCode: "Room code",
  createRoom: "Create room",
  joinRoom: "Join room",
  createHint: "Start a new game and invite your friends.",
  newRoom: "Start another room",

  waiting: "Waiting for players",
  invite: "Send this code or link to your friends. Each one plays on their own device.",
  share: "Share link",
  copied: "Link copied",
  start: "Start game",
  waitForHost: (host) => `${host} starts the game when everyone is here.`,
  needPlayers: "You need at least 2 players. With 3 or more, saboteurs stay anonymous.",
  you: "you",
  offline: "offline",
  darkMode: "Dark mode",
  lightMode: "Light mode",
  emptySeat: "Open seat",
  choosePiece: "Choose your piece",
  piece: {
    Hat: "Fedora",
    Car: "Car",
    Cat: "Cat",
    Briefcase: "Briefcase",
    TopHat: "Top hat",
    Duck: "Duck",
    Dog: "Dog",
    Rocket: "Rocket",
    Penguin: "Penguin",
    Raccoon: "Raccoon",
    Train: "Train",
  },
  leave: "Leave",
  confirmLeave: "Leave the game? Your properties go back to the bank and you cannot return.",
  reconnecting: "Connection lost. Reconnecting…",

  round: (n) => `Round ${n}`,
  nextTax: (n, now) => (now ? "Tax this round" : `Tax in round ${n}`),
  yourTurn: {
    ROLL: "Your turn. Roll the dice.",
    MOVE: "Pick one of the marked squares.",
    MANAGE: "Buy, build or sabotage. End your turn when you are done.",
  },
  otherTurn: { ROLL: "is about to roll", MOVE: "is choosing where to go", MANAGE: "is doing business" },
  youAreOut: "You are out. You can keep watching.",
  wins: (name) => `${name} wins!`,
  youWin: "You win!",
  nobodyWins: "Everyone is broke. Nobody wins.",

  roll: "Roll dice",
  rideHint: "You are on a terminal. Before rolling, you can tap another one to ride there.",
  move: "Move here",
  ride: (fare) => (fare ? `Ride here for ${fare}` : "Ride here for free"),
  endTurn: "End turn",
  buy: (price) => `Buy for ${price}`,
  sell: (value) => `Sell for ${value}`,
  confirmSell: (value) => `Sell this property and everything on it for ${value} credits?`,

  credits: "Credits",
  income: "Income per round",
  tax: "Next tax",
  higher: "raised by an event",
  onlyYou: "Only you can see this",
  voucher: { PROPERTY: "property", BUILDING: "building", PERK: "perk", SABOTAGE: "sabotage" },
  voucherOff: (percent, kind, count) => `${percent}% off next ${kind}${count > 1 ? ` ×${count}` : ""}`,
  boost: (percent, type, rounds) => `${type} +${percent}%, ${rounds} ${rounds === 1 ? "round" : "rounds"} left`,

  tier: (n) => `Tier ${n}`,
  owner: "Owner",
  nobody: "Nobody",
  price: "Price",
  landIncome: "Land income per round",
  rent: "Rent for visitors",
  fare: "Fare for visitors",
  selectSquare: "Tap a square to see what is on it.",
  buildings: (n, max) => `Buildings ${n}/${max}`,
  perks: "Perks",
  buildHere: "Build",
  costsHere: "Building costs here",
  disrupted: (rounds) => `Disrupted: earning less for ${rounds} more ${rounds === 1 ? "round" : "rounds"}`,
  type: {
    Residential: "Residential",
    Commercial: "Commercial",
    Industrial: "Industrial",
    Administrative: "Administrative",
    TransportTerminal: "Transport terminal",
    Service: "Service",
  },
  typeHint: {
    TransportTerminal: "The fare grows with each terminal its owner has.",
    Service: "Each service you own makes your buildings 5% cheaper.",
  },
  building: {
    House: "House",
    Store: "Store",
    Factory: "Factory",
    AdministrativeBuilding: "Administrative building",
  },
  buildingEffect: {
    House: (b) => `+${b.rent} rent`,
    Store: (b) => `+${b.income} per round`,
    Factory: (b) => `+${b.income} per round, boosts your stores`,
    AdministrativeBuilding: () => "-10% on all your tax",
  },
  perk: {
    LUXURY_FINISHES: "Luxury finishes",
    IMPROVED_LOGISTICS: "Improved logistics",
    SECURITY: "Security",
  },
  perkEffect: {
    LUXURY_FINISHES: "+25% rent",
    IMPROVED_LOGISTICS: "+5% income",
    SECURITY: "Weakens sabotage by 50%, 70%, then 90%",
  },
  level: (n) => `level ${n}`,

  sabotage: "Sabotage",
  sabotageLater: (round) => `Agents are for hire from round ${round}.`,
  sabotageLeft: (n) => `${n} left this turn`,
  sabotageKind: { DISRUPTION: "Disrupt", DAMAGE: "Damage" },
  sabotageEffect: {
    DISRUPTION: (rounds) => `Its buildings earn less for ${rounds} rounds`,
    DAMAGE: () => "The owner pays for repairs",
  },
  sabotageRisk: (fine) => `It strikes 2 to 6 rival turns from now. If your agents are caught, you are named and fined ${fine}.`,
  sabotageOrdered: "Agents hired. Nobody else knows.",

  logTitle: "What happened",
  logEmpty: "Nothing yet.",
  log: {
    RIDE: (e) => `${e.who} rode the train to ${e.where}${e.amount ? ` for ${e.amount}` : ""}`,
    MOVE: (e) => `${e.who} moved to ${e.where}`,
    RENT: (e) => `${e.who} owed ${e.amount} for landing there`,
    BUY: (e) => `${e.who} bought ${e.where}`,
    BUILD: (e) => `${e.who} built on ${e.where}: ${text.building[e.detail]}`,
    PERK: (e) => `${e.who} upgraded ${e.where}: ${text.perk[e.detail]}`,
    SELL: (e) => `${e.who} sold ${e.where}`,
    INCOME: () => "Everyone collected income",
    TAX: () => "Everyone paid tax",
    OUT: (e) => `${e.who} could not pay and is out`,
    LEAVE: (e) => `${e.who} left the game`,
    SABOTAGE: (e) =>
      `Sabotage! ${e.detail === "DAMAGE" ? "Damage at" : "Disruption at"} ${e.where}, owned by ${e.who}. ` +
      (e.culprit ? `Caught: ${e.culprit}.` : "Nobody was caught."),
    EVENT: (e, rules) => `${e.personal ? "Just for you" : "For everyone"}: ${text.event[e.event](e.detail, rules)}`,
  },
  event: {
    Voucher: (kind, r) => `${r.voucher_percent}% off the next ${text.voucher[kind]}.`,
    IncomeBoost: (type, r) => `${text.type[type]} land earns ${r.boost_percent}% more for ${r.boost_rounds} rounds.`,
    BonusMoney: (_, r) => `the bank pays out ${r.bonus} credits.`,
    HigherTax: (_, r) => `the next tax is ${r.tax_percent}% higher.`,
    Repairs: (scope) =>
      ({
        ONE: "one property with buildings needs repairs.",
        SEVERAL: "several properties with buildings need repairs.",
        ALL: "every property with buildings needs repairs.",
      })[scope],
  },
  column: "ABCDEFG",

  handbook: {
    title: "Rules",
    close: "Close",
    yourTurn: "It's your turn!",
    squares: "Squares",
    withoutSecurity: "No Security",
    caught: "Caught",
    // A string is a paragraph, a list is a bulleted list, { icons } is a list with
    // an icon for each item, and { table } is drawn by app.js.
    sections: (r) => [
      {
        title: "Goal",
        parts: [
          `Everyone starts in the middle of the board with ${r.starting_credits} credits. Buy properties, build on them, and make your rivals run out of money. A player who cannot pay a debt is out. The last one left wins.`,
        ],
      },
      {
        title: "Your turn",
        parts: [
          [
            "Roll two dice with 3 sides each.",
            "Use one die for each direction, or add both in one direction. With a 2 and a 3 you can move 2 up and 3 left, or 5 to one side.",
            "If the square belongs to a rival, you pay its rent or fare.",
            "Buy the square you are on, if nobody owns it. You can also build on, upgrade or sell any property you own, and sabotage rivals.",
            `End your turn. You have ${r.turn_seconds} seconds for all of it. After that the game finishes your turn for you, and after ${r.max_missed_turns} missed turns in a row you are out.`,
          ],
        ],
      },
      {
        title: "Income and tax",
        parts: [
          "A round ends when everyone has played. Then each property pays its owner.",
          `Every ${r.tax_interval} rounds, after collecting income, you pay ${r.tax_per_property} credits of tax for each property you own.`,
        ],
      },
      {
        title: "Properties",
        parts: [
          `Each property has a tier, shown as 1 to 3 dots. The land alone pays ${r.land_income.join(" / ")} credits per round, by tier. These are the prices:`,
          { table: "prices" },
          `The bank buys a property back for ${r.resale_percent}% of its price and of what its buildings cost there.`,
        ],
      },
      {
        title: "Buildings",
        parts: [
          `Each property has room for ${r.max_buildings} buildings. The cost depends on the land:`,
          { table: "buildings" },
          { icons: [
            ["House", `House: visitors pay you ${r.buildings.House.rent} of rent.`],
            ["Store", `Store: pays you ${r.buildings.Store.income} per round.`],
            ["Factory", `Factory: pays you ${r.buildings.Factory.income} per round and boosts all your stores. Your first 4 factories add 10% each, the next 4 add 8%, the next 4 add 6%, and so on down to 0%.`],
            ["AdministrativeBuilding", `Administrative building: cuts all your tax by ${r.administrative_tax_percent}%. Each extra one cuts what is left.`],
          ] },
        ],
      },
      {
        title: "Perks",
        parts: [
          { icons: [
            ["LuxuryFinishes", `Luxury finishes (${r.perk_costs.LUXURY_FINISHES}): +25% rent on that property.`],
            ["ImprovedLogistics", `Improved logistics (${r.perk_costs.IMPROVED_LOGISTICS}): +5% income on that property. Only for commercial and industrial land.`],
            ["Security", `Security (${r.perk_costs.SECURITY} per level, up to 3): weakens sabotage on that property. Only you can see it.`],
          ] },
          "Transport terminals and services take no buildings or perks.",
        ],
      },
      {
        title: "Transport terminals and services",
        parts: [
          "If you start your turn on a terminal, you can ride to another one before rolling. You can ride once per turn.",
          `Landing on or riding to a rival's terminal costs ${r.terminal_fare} credits for each terminal that rival owns.`,
          `Each service you own makes your buildings ${r.service_discount_percent}% cheaper.`,
        ],
      },
      {
        title: "Sabotage",
        parts: [
          `From round ${r.sabotage_first_round} you can secretly hire agents against a rival's property that has buildings. You get a random limit of ${r.sabotages_per_turn[0]} to ${r.sabotages_per_turn[1]} per turn. The first costs ${r.sabotage_cost} credits, and each further one in the same turn costs ${r.sabotage_cost_increase} more.`,
          `They strike after ${r.sabotage_delay[0]} to ${r.sabotage_delay[1]} turns of other players. Not even you know exactly when.`,
          { icons: [
            ["Disruption", `Disrupt: the buildings earn less income and rent for ${r.disruption_rounds} rounds.`],
            ["Damage", "Damage: the owner pays for repairs, a share of what the buildings cost."],
          ] },
          "Security weakens both, and makes it easier to catch you:",
          { table: "sabotage" },
          `Everyone sees what was hit, but not who did it. If your agents are caught, you are named and pay a fine of ${r.sabotage_fine}.`,
        ],
      },
      {
        title: "Random events",
        parts: [
          "Rolling the dice can set off a surprise. Some are just for you, and others affect everyone.",
          { icons: [
            ["Voucher", `Voucher: ${r.voucher_percent}% off your next property, building, perk or sabotage. It is used automatically.`],
            ["IncomeBoost", `Boost: one type of property earns ${r.boost_percent}% more for ${r.boost_rounds} rounds.`],
            ["BonusMoney", `Bonus: the bank pays ${r.bonus} credits.`],
            ["HigherTax", `Higher tax: your next tax goes up ${r.tax_percent}%.`],
            ["Repairs", `Repairs: you pay ${r.event_repair_percent}% of what the buildings cost on one, several or all of your properties. This never knocks you out.`],
          ] },
        ],
      },
      {
        title: "What rivals can see",
        parts: [
          "They see where you are, what you own and what you build. They never see your credits, vouchers, Security levels, personal events or the sabotages you order.",
        ],
      },
    ],
  },

  errors: {
    bad_name: "Use a name of 1 to 16 characters.",
    name_taken: "Someone in that room already has this name.",
    room_not_found: "There is no room with that code.",
    room_full: "That room is full.",
    piece_taken: "Someone just took that piece. Pick another one.",
    game_started: "That game has already started.",
    server_full: "The server is full. Try again later.",
    unknown_player: "You are no longer in that room.",
    too_few_players: "You need at least 2 players.",
    other: "That is not possible right now.",
    network: "Could not reach the server. Check your connection.",
  },
};

export default text;
