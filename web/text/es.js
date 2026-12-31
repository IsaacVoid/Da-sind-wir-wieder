// The Spanish version of en.js, with the same keys.

const rounds = (n) => `${n} ${n === 1 ? "ronda" : "rondas"}`;

const text = {
  title: "Da sind wir wieder",
  tagline: "Compra, construye y sabotea hasta ser el último en pie.",
  yourName: "Tu nombre",
  roomCode: "Código de sala",
  createRoom: "Crear sala",
  joinRoom: "Entrar",
  createHint: "Empieza una partida nueva e invita a tus amigos.",
  newRoom: "Crear otra sala",

  waiting: "Esperando jugadores",
  invite: "Manda este código o enlace a tus amigos. Cada quien juega en su propio dispositivo.",
  share: "Compartir enlace",
  copied: "Enlace copiado",
  start: "Empezar la partida",
  waitForHost: (host) => `${host} empieza la partida cuando estén todos.`,
  needPlayers: "Se necesitan al menos 2 jugadores. Con 3 o más, los saboteadores siguen siendo anónimos.",
  you: "tú",
  offline: "sin conexión",
  darkMode: "Modo oscuro",
  lightMode: "Modo claro",
  emptySeat: "Lugar libre",
  choosePiece: "Elige tu ficha",
  piece: {
    Hat: "Sombrero",
    Car: "Auto",
    Cat: "Gato",
    Briefcase: "Maletín",
    TopHat: "Sombrero de copa",
    Duck: "Pato",
    Dog: "Perro",
    Rocket: "Cohete",
    Penguin: "Pingüino",
    Raccoon: "Mapache",
    Train: "Tren",
  },
  leave: "Salir",
  confirmLeave: "¿Salir de la partida? Tus propiedades regresan al banco y no podrás volver.",
  reconnecting: "Se perdió la conexión. Reconectando…",

  round: (n) => `Ronda ${n}`,
  nextTax: (n, now) => (now ? "Impuestos: esta ronda" : `Impuestos: ronda ${n}`),
  yourTurn: {
    ROLL: "Es tu turno. Tira los dados.",
    MOVE: "Elige una de las casillas marcadas.",
    MANAGE: "Compra, construye o sabotea. Termina tu turno cuando acabes.",
  },
  otherTurn: { ROLL: "está por tirar los dados", MOVE: "está eligiendo a dónde ir", MANAGE: "está haciendo negocios" },
  youAreOut: "Quedaste fuera. Puedes seguir viendo la partida.",
  wins: (name) => `¡Ganó ${name}!`,
  youWin: "¡Ganaste!",
  nobodyWins: "Todos están en quiebra. Nadie gana.",

  roll: "Tirar los dados",
  rideHint: "Estás en una terminal. Antes de tirar, puedes tocar otra para viajar hasta ella.",
  move: "Mover aquí",
  ride: (fare) => (fare ? `Viajar aquí por ${fare}` : "Viajar aquí gratis"),
  endTurn: "Terminar turno",
  buy: (price) => `Comprar por ${price}`,
  sell: (value) => `Vender por ${value}`,
  confirmSell: (value) => `¿Vender esta propiedad y todo lo que tiene por ${value} créditos?`,

  credits: "Créditos",
  income: "Ingresos por ronda",
  tax: "Próximo impuesto",
  higher: "subió por un evento",
  onlyYou: "Solo tú puedes ver esto",
  voucher: { PROPERTY: "propiedad", BUILDING: "construcción", PERK: "mejora", SABOTAGE: "sabotaje" },
  voucherOff: (percent, kind, count) => `${percent}% de descuento: ${kind}${count > 1 ? ` ×${count}` : ""}`,
  boost: (percent, type, n) => `${type} +${percent}%, ${n === 1 ? "queda" : "quedan"} ${rounds(n)}`,

  tier: (n) => `Nivel ${n}`,
  owner: "Dueño",
  nobody: "Nadie",
  price: "Precio",
  landIncome: "Ingresos del terreno por ronda",
  rent: "Renta para visitantes",
  fare: "Pasaje para visitantes",
  selectSquare: "Toca una casilla para ver qué tiene.",
  buildings: (n, max) => `Construcciones ${n}/${max}`,
  perks: "Mejoras",
  buildHere: "Construir",
  costsHere: "Lo que cuesta construir aquí",
  disrupted: (n) => `Interrumpida: gana menos durante ${rounds(n)} más`,
  type: {
    Residential: "Residencial",
    Commercial: "Comercial",
    Industrial: "Industrial",
    Administrative: "Administrativa",
    TransportTerminal: "Terminal de transporte",
    Service: "Servicios",
  },
  typeHint: {
    TransportTerminal: "El pasaje sube con cada terminal que tenga su dueño.",
    Service: "Cada propiedad de servicios que tengas abarata 5% tus construcciones.",
  },
  building: {
    House: "Casa",
    Store: "Tienda",
    Factory: "Fábrica",
    AdministrativeBuilding: "Edificio administrativo",
  },
  buildingEffect: {
    House: (b) => `+${b.rent} de renta`,
    Store: (b) => `+${b.income} por ronda`,
    Factory: (b) => `+${b.income} por ronda e impulsa tus tiendas`,
    AdministrativeBuilding: () => "-10% en todos tus impuestos",
  },
  perk: {
    LUXURY_FINISHES: "Acabados de lujo",
    IMPROVED_LOGISTICS: "Logística mejorada",
    SECURITY: "Seguridad",
  },
  perkEffect: {
    LUXURY_FINISHES: "+25% de renta",
    IMPROVED_LOGISTICS: "+5% de ingresos",
    SECURITY: "Debilita los sabotajes 50%, 70% y luego 90%",
  },
  level: (n) => `nivel ${n}`,

  sabotage: "Sabotaje",
  sabotageLater: (round) => `Podrás contratar agentes desde la ronda ${round}.`,
  sabotageLeft: (n) => `${n === 1 ? "queda" : "quedan"} ${n} en este turno`,
  sabotageKind: { DISRUPTION: "Interrumpir", DAMAGE: "Dañar" },
  sabotageEffect: {
    DISRUPTION: (n) => `Sus construcciones ganan menos durante ${rounds(n)}`,
    DAMAGE: () => "El dueño paga las reparaciones",
  },
  sabotageRisk: (fine) => `Ocurre de 2 a 6 turnos rivales después. Si atrapan a tus agentes, se sabrá que fuiste tú y pagarás una multa de ${fine}.`,
  sabotageOrdered: "Agentes contratados. Nadie más lo sabe.",

  logTitle: "Qué ha pasado",
  logEmpty: "Nada todavía.",
  log: {
    RIDE: (e) => `${e.who} viajó en tren a ${e.where}${e.amount ? ` por ${e.amount}` : ""}`,
    MOVE: (e) => `${e.who} se movió a ${e.where}`,
    RENT: (e) => `A ${e.who} le tocó pagar ${e.amount} por llegar ahí`,
    BUY: (e) => `${e.who} compró ${e.where}`,
    BUILD: (e) => `${e.who} construyó en ${e.where}: ${text.building[e.detail]}`,
    PERK: (e) => `${e.who} mejoró ${e.where}: ${text.perk[e.detail]}`,
    SELL: (e) => `${e.who} vendió ${e.where}`,
    INCOME: () => "Todos cobraron sus ingresos",
    TAX: () => "Todos pagaron impuestos",
    OUT: (e) => `${e.who} no pudo pagar y quedó fuera`,
    LEAVE: (e) => `${e.who} salió de la partida`,
    SABOTAGE: (e) =>
      `¡Sabotaje! ${e.detail === "DAMAGE" ? "Daños" : "Interrupción"} en ${e.where}, de ${e.who}. ` +
      (e.culprit ? `Atraparon a ${e.culprit}.` : "No atraparon a nadie."),
    EVENT: (e, rules) => `${e.personal ? "Solo para ti" : "Para todos"}: ${text.event[e.event](e.detail, rules)}`,
  },
  event: {
    Voucher: (kind, r) => `${r.voucher_percent}% de descuento en la próxima compra de este tipo: ${text.voucher[kind]}.`,
    IncomeBoost: (type, r) => `los terrenos de tipo ${text.type[type]} ganan ${r.boost_percent}% más durante ${rounds(r.boost_rounds)}.`,
    BonusMoney: (_, r) => `el banco reparte ${r.bonus} créditos.`,
    HigherTax: (_, r) => `el próximo impuesto sube ${r.tax_percent}%.`,
    Repairs: (scope) =>
      ({
        ONE: "una propiedad con construcciones necesita reparaciones.",
        SEVERAL: "varias propiedades con construcciones necesitan reparaciones.",
        ALL: "todas las propiedades con construcciones necesitan reparaciones.",
      })[scope],
  },
  column: "ABCDEFG",

  handbook: {
    title: "Reglas",
    close: "Cerrar",
    yourTurn: "¡Es tu turno!",
    squares: "Casillas",
    withoutSecurity: "Sin Seguridad",
    caught: "Te atrapan",
    sections: (r) => [
      {
        title: "Objetivo",
        parts: [
          `Todos empiezan en el centro del tablero con ${r.starting_credits} créditos. Compra propiedades, construye en ellas y haz que tus rivales se queden sin dinero. Quien no puede pagar una deuda queda fuera. Gana el último en pie.`,
        ],
      },
      {
        title: "Tu turno",
        parts: [
          [
            "Tira dos dados de 3 caras.",
            "Usa un dado para cada dirección, o suma los dos en una sola. Con un 2 y un 3 puedes moverte 2 hacia arriba y 3 a la izquierda, o 5 hacia un lado.",
            "Si la casilla es de un rival, pagas su renta o su pasaje.",
            "Compra la casilla en la que estás, si no tiene dueño. También puedes construir, mejorar o vender cualquiera de tus propiedades, y sabotear a tus rivales.",
            `Termina tu turno. Tienes ${r.turn_seconds} segundos para todo. Después, el juego lo termina por ti, y si pierdes ${r.max_missed_turns} turnos seguidos quedas fuera.`,
          ],
        ],
      },
      {
        title: "Ingresos e impuestos",
        parts: [
          "Una ronda termina cuando todos jugaron su turno. Entonces cada propiedad le paga a su dueño.",
          `Cada ${r.tax_interval} rondas, después de cobrar tus ingresos, pagas ${r.tax_per_property} créditos de impuestos por cada propiedad que tengas.`,
        ],
      },
      {
        title: "Propiedades",
        parts: [
          `Cada propiedad tiene un nivel, que se muestra con 1 a 3 puntos. Por sí solo, el terreno paga ${r.land_income.join(" / ")} créditos por ronda, según el nivel. Estos son los precios:`,
          { table: "prices" },
          `El banco te compra una propiedad por el ${r.resale_percent}% de su precio y de lo que cuestan ahí sus construcciones.`,
        ],
      },
      {
        title: "Construcciones",
        parts: [
          `En cada propiedad caben ${r.max_buildings} construcciones. El costo depende del terreno:`,
          { table: "buildings" },
          { icons: [
            ["House", `Casa: los visitantes te pagan ${r.buildings.House.rent} de renta.`],
            ["Store", `Tienda: te paga ${r.buildings.Store.income} por ronda.`],
            ["Factory", `Fábrica: te paga ${r.buildings.Factory.income} por ronda e impulsa todas tus tiendas. Tus primeras 4 fábricas suman 10% cada una, las siguientes 4 suman 8%, las siguientes 4 suman 6%, y así hasta llegar a 0%.`],
            ["AdministrativeBuilding", `Edificio administrativo: baja todos tus impuestos ${r.administrative_tax_percent}%. Cada edificio extra baja lo que queda.`],
          ] },
        ],
      },
      {
        title: "Mejoras",
        parts: [
          { icons: [
            ["LuxuryFinishes", `Acabados de lujo (${r.perk_costs.LUXURY_FINISHES}): +25% de renta en esa propiedad.`],
            ["ImprovedLogistics", `Logística mejorada (${r.perk_costs.IMPROVED_LOGISTICS}): +5% de ingresos en esa propiedad. Solo para terrenos comerciales e industriales.`],
            ["Security", `Seguridad (${r.perk_costs.SECURITY} por nivel, hasta 3): debilita los sabotajes en esa propiedad. Solo tú puedes verla.`],
          ] },
          "Las terminales de transporte y los servicios no admiten construcciones ni mejoras.",
        ],
      },
      {
        title: "Terminales de transporte y servicios",
        parts: [
          "Si empiezas tu turno en una terminal, puedes viajar a otra antes de tirar los dados. Puedes viajar una vez por turno.",
          `Llegar a la terminal de un rival, al moverte o al viajar, cuesta ${r.terminal_fare} créditos por cada terminal que tenga ese rival.`,
          `Cada propiedad de servicios que tengas abarata ${r.service_discount_percent}% tus construcciones.`,
        ],
      },
      {
        title: "Sabotaje",
        parts: [
          `Desde la ronda ${r.sabotage_first_round} puedes contratar agentes en secreto contra una propiedad rival que tenga construcciones. En cada turno tienes un límite al azar de ${r.sabotages_per_turn[0]} a ${r.sabotages_per_turn[1]}. El primero cuesta ${r.sabotage_cost} créditos, y cada uno más en el mismo turno cuesta ${r.sabotage_cost_increase} más.`,
          `Ocurren después de ${r.sabotage_delay[0]} a ${r.sabotage_delay[1]} turnos de otros jugadores. Ni siquiera tú sabes exactamente cuándo.`,
          { icons: [
            ["Disruption", `Interrumpir: las construcciones generan menos ingresos y renta durante ${r.disruption_rounds} rondas.`],
            ["Damage", "Dañar: el dueño paga reparaciones, una parte de lo que cuestan las construcciones."],
          ] },
          "La Seguridad debilita los dos, y hace más fácil que te atrapen:",
          { table: "sabotage" },
          `Todos ven qué propiedad fue atacada, pero no quién lo hizo. Si atrapan a tus agentes, se sabe que fuiste tú y pagas una multa de ${r.sabotage_fine}.`,
        ],
      },
      {
        title: "Eventos al azar",
        parts: [
          "Al tirar los dados puede ocurrir una sorpresa. Algunas son solo para ti y otras afectan a todos.",
          { icons: [
            ["Voucher", `Descuento: ${r.voucher_percent}% menos en tu próxima propiedad, construcción, mejora o sabotaje. Se usa automáticamente.`],
            ["IncomeBoost", `Impulso: un tipo de propiedad gana ${r.boost_percent}% más durante ${r.boost_rounds} rondas.`],
            ["BonusMoney", `Bono: el banco paga ${r.bonus} créditos.`],
            ["HigherTax", `Más impuestos: tu próximo impuesto sube ${r.tax_percent}%.`],
            ["Repairs", `Reparaciones: pagas el ${r.event_repair_percent}% de lo que cuestan las construcciones en una, varias o todas tus propiedades. Esto nunca te deja fuera.`],
          ] },
        ],
      },
      {
        title: "Qué pueden ver tus rivales",
        parts: [
          "Ven dónde estás, qué tienes y qué construyes. Nunca ven tus créditos, tus descuentos, tus niveles de Seguridad, tus eventos personales ni los sabotajes que contratas.",
        ],
      },
    ],
  },

  errors: {
    bad_name: "Usa un nombre de 1 a 16 caracteres.",
    name_taken: "Alguien en esa sala ya tiene ese nombre.",
    room_not_found: "No hay ninguna sala con ese código.",
    room_full: "Esa sala está llena.",
    piece_taken: "Alguien acaba de tomar esa ficha. Elige otra.",
    game_started: "Esa partida ya empezó.",
    server_full: "El servidor está lleno. Inténtalo más tarde.",
    unknown_player: "Ya no estás en esa sala.",
    too_few_players: "Se necesitan al menos 2 jugadores.",
    other: "Eso no se puede hacer ahora.",
    network: "No se pudo conectar con el servidor. Revisa tu conexión.",
  },
};

export default text;
