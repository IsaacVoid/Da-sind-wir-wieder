import en from "./text/en.js";
import es from "./text/es.js";

// To add a language, translate text/en.js and list it here.
const LANGUAGES = {
  en: { name: "English", text: en },
  es: { name: "Español", text: es },
};

const ofDevice = navigator.languages.map((tag) => tag.slice(0, 2)).find((code) => code in LANGUAGES);

export let language;
export let text; // Every word the players read, in their language.

export const languages = Object.entries(LANGUAGES).map(([code, { name }]) => ({ code, name }));

function use(code) {
  language = code;
  text = LANGUAGES[code].text;
  document.documentElement.lang = code;
}

export function chooseLanguage(code) {
  localStorage.setItem("language", code);
  use(code);
}

const saved = localStorage.getItem("language");
use(saved in LANGUAGES ? saved : ofDevice ?? "en");
