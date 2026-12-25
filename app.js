/* Carnet de musculation — application web hors ligne, données synchronisées dans un dépôt GitHub privé. */
"use strict";

// ============================================================ Constantes
const APP_VERSION = "1.19.0";
/** Vrai quand la page tourne dans l'appli Android (coque Capacitor). */
const NATIVE = !!(window.Capacitor && window.Capacitor.isNativePlatform && window.Capacitor.isNativePlatform());
const LS_KEYS = { db: "cm.db", meta: "cm.meta", cfg: "cm.cfg", draft: "cm.draft", poids: "cm.poids" };
const DIFF = [
  { v: 1, t: "Très facile", c: "#16a34a" },
  { v: 2, t: "Facile", c: "#65a30d" },
  { v: 3, t: "Correct", c: "#ca8a04" },
  { v: 4, t: "Dur", c: "#ea580c" },
  { v: 5, t: "Max", c: "#dc2626" }
];
const DEFAULT_CFG = {
  owner: "Hiluluk-Elerias",
  repo: "Carnet-de-musculation-data",
  branch: "main",
  token: "",
  poidsCorps: 70,
  barres: [{ nom: "Barre droite", poids: 20 }, { nom: "Barre EZ", poids: 10 }],
  disques: [20, 15, 10, 5, 2.5, 1.25],
  son: true,
  poidsAuto: true,
  theme: "sombre",
  nutriRepo: "Carnet-nutrition-data"
};
/** Reps en réserve → difficulté (1 = très facile … 5 = max). */
const RIR_DIFF = [5, 4, 3, 2, 1];

// ============================================================ Petits outils
const $ = (s, root = document) => root.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const num = (v) => { const n = parseFloat(String(v ?? "").replace(",", ".")); return Number.isFinite(n) ? n : 0; };
const fmt = (x, d = 2) => { const p = Math.pow(10, d); return (Math.round(num(x) * p) / p).toString().replace(".", ","); };
const uid = () => Date.now().toString(36) + Math.random().toString(36).slice(2, 7);
const todayISO = () => { const d = new Date(); return d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0") + "-" + String(d.getDate()).padStart(2, "0"); };
const dateLong = (iso) => iso ? new Date(iso + "T12:00:00").toLocaleDateString("fr-FR", { weekday: "short", day: "numeric", month: "short", year: "numeric" }) : "";
const dateShort = (iso) => iso ? new Date(iso + "T12:00:00").toLocaleDateString("fr-FR", { day: "2-digit", month: "2-digit" }) : "";
const slug = (s) => String(s).normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "") || "exo";
const dur = (sec) => { sec = Math.max(0, Math.round(sec)); const h = Math.floor(sec / 3600), m = Math.floor((sec % 3600) / 60), s = sec % 60; return h ? `${h} h ${String(m).padStart(2, "0")}` : `${m}:${String(s).padStart(2, "0")}`; };
const restLabel = (s) => { s = num(s); return s >= 60 ? `${Math.floor(s / 60)} min${s % 60 ? " " + (s % 60) : ""}` : `${s} s`; };
function lsGet(k, fallback) { try { const v = JSON.parse(localStorage.getItem(k)); return v ?? fallback; } catch (e) { return fallback; } }
function lsSet(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) { toast("Stockage du téléphone plein ou indisponible."); } }
function toast(msg) { const t = document.createElement("div"); t.className = "toast"; t.setAttribute("role", "status"); t.textContent = msg; document.body.appendChild(t); setTimeout(() => t.remove(), 2800); }

// ============================================================ État
let CFG = Object.assign({}, DEFAULT_CFG, lsGet(LS_KEYS.cfg, {}));
let DB = Object.assign({ exercices: [], programmes: [], seances: [], grimpe: [] }, lsGet(LS_KEYS.db, {}));
let META = Object.assign({ modIds: [], delIds: [], grMod: [], grDel: [], dirtyProg: false, lastSync: 0, lastError: "" }, lsGet(LS_KEYS.meta, {}));
let DRAFT = lsGet(LS_KEYS.draft, null);
let POIDS = Object.assign({ list: [], maj: 0, err: "" }, lsGet(LS_KEYS.poids, {}));
const UI = { route: "accueil", param: null, progEdit: null, syncing: false, syncAgain: false, syncText: "" };

function saveDB() { lsSet(LS_KEYS.db, DB); lsSet(LS_KEYS.meta, META); }
function saveCfg() { lsSet(LS_KEYS.cfg, CFG); }
function saveDraft() { lsSet(LS_KEYS.draft, DRAFT); if (typeof updateOngoing === "function") updateOngoing(); }
const exo = (id) => DB.exercices.find((e) => e.id === id) || { id, nom: id, mode: "charge", min: 8, max: 12, incr: 2, repos: 90, unite: "" };
const sortedSeances = () => DB.seances.slice().sort((a, b) => (b.date || "").localeCompare(a.date || "") || (b.num || 0) - (a.num || 0));
const nextNum = () => DB.seances.reduce((m, s) => Math.max(m, s.num || 0), 0) + 1;

// ============================================================ Thème
const sombreAuto = window.matchMedia("(prefers-color-scheme: dark)");
/** Applique le thème choisi dans Réglages : « sombre », « clair » ou « auto » (celui du téléphone). index.html fait la même chose avant l'affichage. */
function appliquerTheme() {
  const sombre = CFG.theme === "auto" ? sombreAuto.matches : CFG.theme !== "clair";
  document.documentElement.dataset.mode = sombre ? "sombre" : "clair";
  const m = document.querySelector('meta[name="theme-color"]'); if (m) m.content = sombre ? "#0b0d10" : "#f2f4f7";
}
sombreAuto.addEventListener("change", appliquerTheme);
appliquerTheme();

// ============================================================ Calculs (charges, records, progression)
// Modes : "charge" (kg), "corps" (poids du corps ± lest), "temps" (secondes tenues), "intervalles" (suspensions, ex. poutre 7 s / 3 s).
const isTemps = (e) => e.mode === "temps";
const isInter = (e) => e.mode === "intervalles";
const isCorps = (e) => e.mode === "corps" || isTemps(e) || isInter(e);
const hasE1rm = (e) => e.mode === "charge" || e.mode === "corps" || !e.mode;
/** Champ de la série qui porte la performance : secondes pour un exercice au temps, sinon reps (ou suspensions). */
const vKey = (e) => (isTemps(e) ? "sec" : "reps");
const vOf = (z, e) => num(z[vKey(e)]);
const vUnit = (e) => (isTemps(e) ? "s" : isInter(e) ? "susp." : "reps");
const vLabel = (v, e) => (isTemps(e) ? `${v} s` : isInter(e) ? `${v} susp.` : `${v} reps`);
const fourchette = (e) => `${e.min}–${e.max} ${vUnit(e)}`;
/** Charge affichée : pour le poids du corps, 0 = PdC, positif = lest, négatif = assistance. */
/** Exercice à deux haltères : on note le poids d'un haltère, le volume compte les deux. */
const paire = (e) => !isCorps(e) && (e.paire === true || (e.paire === undefined && /2 halt[eè]res|deux halt[eè]res/i.test(e.unite || "")));
function kgLabel(kg, e) {
  if (kg === null || kg === undefined || kg === "") return "—";
  const k = num(kg);
  if (isCorps(e)) return k === 0 ? "PdC" : k > 0 ? `PdC +${fmt(k)}` : `PdC −${fmt(-k)}`;
  return paire(e) ? `2 × ${fmt(k)} kg` : `${fmt(k)} kg`;
}
/** Poids de corps utilisé dans les calculs : moyenne des 7 derniers jours du carnet nutrition, sinon la valeur saisie. */
function poidsActuel() {
  if (CFG.poidsAuto && POIDS.list.length) {
    const last = POIDS.list[POIDS.list.length - 1][0];
    const from = new Date(new Date(last + "T12:00:00").getTime() - 6 * 864e5).toISOString().slice(0, 10);
    const w = POIDS.list.filter(([d]) => d >= from).map(([, k]) => k);
    if (w.length) return Math.round((w.reduce((a, b) => a + b, 0) / w.length) * 10) / 10;
  }
  return num(CFG.poidsCorps) || 70;
}
const effLoad = (kg, e, pc) => (isCorps(e) ? (pc || poidsActuel()) + num(kg) : num(kg));
const e1rm = (kg, reps, e, pc) => { if (!hasE1rm(e)) return 0; const L = effLoad(kg, e, pc); const r = num(reps); return r > 0 && L > 0 ? L * (1 + r / 30) : 0; };
const workSets = (x) => (x.series || []).filter((s) => s.t !== "E");
/** Score d'une série pour comparer les séances : 1RM estimé, ou secondes, ou lest pour les intervalles. */
function setScore(z, e, pc) { return isTemps(e) ? effLoad(z.kg, e, pc) * num(z.sec) / 100 : isInter(e) ? effLoad(z.kg, e, pc) * num(z.reps) / 10 : e1rm(z.kg, z.reps, e, pc); }
function exoVolume(x, e, pc) { return hasE1rm(e) ? workSets(x).reduce((t, z) => t + effLoad(z.kg, e, pc) * num(z.reps), 0) * (paire(e) ? 2 : 1) : 0; }
function seanceVolume(s) { return (s.exercices || []).reduce((t, x) => t + exoVolume(x, exo(x.exo), s.pc), 0); }
/** Difficulté d'un exercice : celle notée, sinon déduite des reps en réserve de la série la plus dure. */
function diffOf(x) {
  if (x.difficulte) return num(x.difficulte);
  const r = workSets(x).filter((z) => z.rir !== undefined && z.rir !== null && z.rir !== "").map((z) => num(z.rir));
  return r.length ? RIR_DIFF[Math.min(4, Math.min(...r))] : null;
}

/** Historique d'un exercice, du plus ancien au plus récent. */
function historyOf(exoId, seances = DB.seances) {
  return seances.filter((s) => (s.exercices || []).some((x) => x.exo === exoId && workSets(x).length))
    .sort((a, b) => (a.date || "").localeCompare(b.date || "") || (a.num || 0) - (b.num || 0))
    .map((s) => ({ s, x: s.exercices.find((x) => x.exo === exoId && workSets(x).length) }));
}
function bestOf(exoId, seances = DB.seances) {
  const e = exo(exoId);
  const r = { e1rm: 0, e1rmSet: null, maxKg: -Infinity, maxKgSet: null, volSeance: 0, maxReps: 0, score: 0 };
  for (const { s, x } of historyOf(exoId, seances)) {
    for (const st of workSets(x)) {
      const v = e1rm(st.kg, st.reps, e, s.pc);
      if (v > r.e1rm) { r.e1rm = v; r.e1rmSet = { ...st, date: s.date }; }
      if (num(st.kg) > r.maxKg || (num(st.kg) === r.maxKg && vOf(st, e) > vOf(r.maxKgSet || {}, e))) { r.maxKg = num(st.kg); r.maxKgSet = { ...st, date: s.date }; }
      r.maxReps = Math.max(r.maxReps, vOf(st, e));
      r.score = Math.max(r.score, setScore(st, e, s.pc));
    }
    r.volSeance = Math.max(r.volSeance, exoVolume(x, e, s.pc));
  }
  return r;
}
/** Meilleure charge pour chaque nombre de reps (ou meilleure durée pour chaque lest), du plus petit au plus grand. */
function recordsParReps(exoId) {
  const e = exo(exoId), parDuree = isTemps(e), out = new Map();
  for (const { s, x } of historyOf(exoId)) for (const z of workSets(x)) {
    const cle = parDuree ? num(z.kg) : num(z.reps), val = parDuree ? num(z.sec) : num(z.kg);
    if (!parDuree && !cle) continue;
    const old = out.get(cle);
    if (!old || val > old.val) out.set(cle, { cle, val, date: s.date, id: s.id, rm: e1rm(z.kg, z.reps, e, s.pc) });
  }
  return [...out.values()].sort((a, b) => a.cle - b.cle);
}
/** Séances d'affilée sans progrès, où l'exercice a vraiment été fait, avant de conseiller une décharge. */
const STAGNE_SEANCES = 3;
/** Au-delà de ce nombre de jours sans faire l'exercice, le repos a déjà joué le rôle de décharge : le compteur repart de zéro. */
const STAGNE_PAUSE = 14;
const joursEntre = (a, b) => Math.round((new Date(b + "T12:00:00") - new Date(a + "T12:00:00")) / 864e5);
/** Stagnation : aucun progrès sur les dernières séances où l'exercice a été fait (depuis la dernière décharge, reprise ou longue pause). */
function stagnation(exoId) {
  const e = exo(exoId);
  let h = historyOf(exoId);
  // Une décharge ou une reprise remet le compteur à zéro.
  const lastDl = h.map((o) => !!(o.s.decharge || o.s.reprise)).lastIndexOf(true);
  if (lastDl >= 0) h = h.slice(lastDl + 1);
  // Une longue pause aussi, qu'elle soit entre deux séances ou en cours.
  if (!h.length || joursEntre(h[h.length - 1].s.date, todayISO()) > STAGNE_PAUSE) return false;
  for (let i = h.length - 1; i > 0; i--) if (joursEntre(h[i - 1].s.date, h[i].s.date) > STAGNE_PAUSE) { h = h.slice(i); break; }
  // Il faut une séance de référence, puis STAGNE_SEANCES séances sans la dépasser.
  if (h.length < STAGNE_SEANCES + 1) return false;
  const sc = h.map(({ s, x }) => Math.max(...workSets(x).map((z) => setScore(z, e, s.pc))));
  const before = Math.max(...sc.slice(0, -STAGNE_SEANCES)), recent = Math.max(...sc.slice(-STAGNE_SEANCES));
  // Pas de progrès alors que c'était dur : sans difficulté (moyenne < 3), c'est plutôt une charge trop légère.
  const dMoy = h.slice(-STAGNE_SEANCES).reduce((t, o) => t + (diffOf(o.x) || 3), 0) / STAGNE_SEANCES;
  return recent <= before * 1.005 && dMoy >= 3;
}
// ============================================================ Objectifs
/** Meilleure série (au score) d'une liste de séries de travail. */
function meilleureSerie(series, e, pc) { return workSets({ series }).reduce((m, z) => (!m || setScore(z, e, pc) > setScore(m, e, pc) ? z : m), null); }
/** État d'un objectif : % atteint entre le point de départ et la cible, comparé à la droite de progression attendue à la date du jour. */
function objectifEtat(e) {
  const o = e && e.objectif;
  if (!o || !o.date || o.reps === undefined) return null;
  const k = vKey(e), pc = poidsActuel();
  const sc = (kg, v) => setScore({ kg: num(kg), reps: num(v), sec: num(v) }, e, pc);
  const h = historyOf(e.id), last = h.length ? h[h.length - 1] : null;
  const best = last ? meilleureSerie(last.x.series, e, pc) : null;
  const deb = o.debut || (best ? { kg: best.kg, reps: num(best[k]), date: todayISO() } : null);
  const cible = sc(o.kg, o.reps), depart = deb ? sc(deb.kg, deb.reps) : 0, actuel = best ? sc(best.kg, best[k]) : depart;
  let pct = cible > depart ? ((actuel - depart) / (cible - depart)) * 100 : actuel >= cible ? 100 : 0;
  pct = Math.max(0, Math.round(pct));
  const t0 = new Date((deb && deb.date) || todayISO()).getTime(), t1 = new Date(o.date).getTime(), now = new Date(todayISO()).getTime();
  const attendu = t1 > t0 ? Math.round(Math.min(1, Math.max(0, (now - t0) / (t1 - t0))) * 100) : 100;
  const statut = pct >= 100 ? { t: "Objectif atteint", c: "ok" } : pct >= attendu + 10 ? { t: "En avance sur la courbe", c: "ok" } : pct >= attendu - 10 ? { t: "Dans la courbe", c: "ok" } : { t: "En retard sur la courbe", c: "retard" };
  // Charge attendue aujourd'hui pour le nombre de reps de l'objectif (exercices à 1RM estimé seulement).
  // Performance attendue aujourd'hui : en reps si la charge de l'objectif est celle du départ, sinon en charge aux reps de l'objectif.
  let auj = null;
  if (hasE1rm(e) && deb && pct < 100 && attendu < 100) {
    if (num(deb.kg) === num(o.kg)) auj = { kg: num(o.kg), reps: Math.round(num(deb.reps) + (num(o.reps) - num(deb.reps)) * attendu / 100) };
    else {
      const visee = depart + (cible - depart) * attendu / 100, L = visee / (1 + num(o.reps) / 30) - (isCorps(e) ? pc : 0);
      auj = { kg: Math.round(L * 2) / 2, reps: num(o.reps) };
    }
  }
  return { o, deb, pct, attendu, statut, auj, actuel: best };
}
function objectifHtml(e, compact = false) {
  const st = objectifEtat(e); if (!st) return "";
  const { o } = st, cibleTxt = `${kgLabel(o.kg, e)} × ${vLabel(num(o.reps), e)}`;
  return `<div class="obj ${st.statut.c}">
    <div class="obj-row"><span>Objectif <b>${esc(cibleTxt)}</b> d'ici le ${esc(dateShort(o.date))}${o.date.slice(0, 4) !== todayISO().slice(0, 4) ? "/" + o.date.slice(2, 4) : ""}</span><b class="obj-pct">${Math.min(st.pct, 999)} %</b></div>
    <div class="obj-bar" role="img" aria-label="${st.pct} % atteint, ${st.attendu} % attendu à ce jour"><i style="width:${Math.min(100, st.pct)}%"></i><s style="left:${st.attendu}%"></s></div>
    ${compact && st.statut.c !== "retard" ? "" : `<div class="small"><b class="obj-st">${esc(st.statut.t)}</b>${st.auj ? ` · attendu aujourd'hui ≈ ${esc(kgLabel(st.auj.kg, e))} × ${st.auj.reps}` : ""}${!compact && st.deb ? ` · départ ${esc(kgLabel(st.deb.kg, e))} × ${num(st.deb.reps)} le ${esc(dateShort(st.deb.date))}` : ""}</div>`}
  </div>`;
}
const pas = (e) => (e.incr >= 4 ? 2 : e.incr > 0 ? Math.min(1, e.incr) : 1);

/** Double progression : difficulté ≤ 3 → on monte la perf jusqu'au haut de la fourchette puis la charge ; 4 → on consolide ; 5 → on allège. */
function suggest(exoId, defaultSets, opts = {}) {
  const e = exo(exoId), k = vKey(e);
  const h = historyOf(exoId);
  const last = h.length ? h[h.length - 1] : null;
  const mode = opts.decharge === "reprise" ? "reprise" : opts.decharge ? "decharge" : "";
  // Recalage du programme : charge imposée tant qu'aucune séance n'a eu lieu après la date « jusqua » (ex. baisse de charge pour la technique).
  const rc = opts.recalage;
  if (rc && rc.kg !== undefined && (!last || (last.s.date || "") <= (rc.jusqua || "")) && mode !== "decharge") {
    return { kg: num(rc.kg), reps: rc.reps !== undefined ? num(rc.reps) : e.min, n: defaultSets || (last ? workSets(last.x).length : 3), consigne: rc.note || "Charge allégée le temps de travailler la technique.", last, depart: !last, stagne: false };
  }
  if (!last) {
    const dp = opts.depart;
    if (dp && (dp.kg !== undefined || dp.reps !== undefined)) return { kg: num(dp.kg), reps: dp.reps !== undefined ? num(dp.reps) : e.min, n: defaultSets || 3, consigne: "Première fois : charge de départ proposée, ajuste si besoin.", last: null, depart: true, stagne: false };
    return { kg: 0, reps: e.min, n: defaultSets || 3, consigne: "Première fois : choisis une charge que tu tiens proprement.", last: null, stagne: false };
  }
  const ws = workSets(last.x);
  const kg = Math.max(...ws.map((z) => num(z.kg)));
  const atKg = ws.filter((z) => num(z.kg) === kg);
  const val = Math.min(...atKg.map((z) => num(z[k])));
  const d = diffOf(last.x) || 3;
  let n = defaultSets || ws.length;
  let out;
  if (d >= 5) out = { kg: kg - e.incr, reps: e.min, consigne: "Trop dur la dernière fois : on allège." };
  else if (d === 4) out = { kg, reps: val, consigne: "On consolide : même charge, même performance." };
  else if (val >= e.max) {
    if (e.incr > 0) out = { kg: kg + e.incr, reps: e.min, consigne: `Haut de fourchette atteint : +${fmt(e.incr)} kg et retour à ${vLabel(e.min, e)}.` };
    else if (isTemps(e)) out = { kg, reps: val + 5, consigne: "Haut de fourchette atteint : 5 s de plus." };
    else out = { kg, reps: val, consigne: "Haut de fourchette atteint : ajoute une série ou ralentis la descente." };
  } else out = { kg, reps: Math.min(e.max, val + (isTemps(e) ? (d <= 2 ? 10 : 5) : d <= 2 ? 2 : 1)), consigne: `Même charge, ${isTemps(e) ? "on tient plus longtemps" : "on ajoute des " + vUnit(e)}.` };
  const stagne = stagnation(exoId);
  if (mode === "reprise") {
    // Reprise après une pause : on repart de la dernière perf, charge −10 %, même nombre de séries.
    if (isTemps(e)) out = { kg, reps: Math.max(e.min, Math.round((val * 0.8) / 5) * 5) };
    else if (isCorps(e)) out = kg > 0 && e.incr > 0 ? { kg: Math.max(0, kg - e.incr), reps: Math.max(e.min, Math.min(e.max, val)) } : { kg, reps: Math.max(e.min, Math.min(e.max, val - 1)) };
    else out = { kg: Math.max(0, Math.floor((kg * 0.9) / pas(e) + 1e-9) * pas(e)), reps: Math.max(e.min, Math.min(e.max, val)) };
    out.consigne = `Reprise : environ −10 % par rapport au ${dateShort(last.s.date)}, garde 2 à 3 reps en réserve.`;
    out.kg = Math.round(out.kg * 100) / 100;
    return { ...out, n, last, stagne: false };
  }
  if (opts.decharge) {
    if (hasE1rm(e) && !isCorps(e)) out.kg = Math.max(0, Math.round((out.kg * 0.9) / pas(e)) * pas(e));
    else if (isCorps(e) && e.incr > 0) out.kg = out.kg - e.incr;
    if (isTemps(e)) out.reps = Math.max(e.min, Math.round(out.reps * 0.7));
    n = Math.max(1, n - 1);
    out.consigne = "Séance de décharge : charge allégée et une série de moins, sans aller à l'échec.";
  } else if (stagne) out.consigne += ` Pas de progrès sur les ${STAGNE_SEANCES} dernières séances de cet exercice : une séance de décharge peut relancer la progression.`;
  out.kg = Math.round(out.kg * 100) / 100;
  return { ...out, n, last, stagne };
}

// ============================================================ Illustrations et muscles
// Dessins : Everkinetic (CC BY-SA 4.0). Photos : Free Exercise DB (domaine public).
// Cartes musculaires : projet wger, d'après Wikimedia Commons.
const IMG_DEFAUT = { tractions: "ek:0087", dips: "ek:0054", rdl: "ek:0118", "curl-inverse": "ek:0257", "split-squat": "ek:0129", "dev-militaire": "ekpng:dumbbell-shoulder-press", "face-pull": "_carte", pallof: "_carte", "releves-jambes": "_carte" };
const DESSINS_LOCAUX = new Set(["0087", "0054", "0118", "0257", "0129"]);
const PHOTOS_LOCALES = new Set(["Pullups", "Face_Pull", "Pallof_Press", "Split_Squat_with_Dumbbells", "Standing_Dumbbell_Press", "Romanian_Deadlift", "Dips_-_Triceps_Version", "Reverse_Barbell_Curl", "Hanging_Leg_Raise"]);
/** Zones de la carte musculaire : [n° de calque, face (f) ou dos (b), nom]. */
const ZONES = {
  pectoraux: [4, "f", "Pectoraux"], "deltoides-ant": [2, "f", "Deltoïdes antérieurs"], "deltoides-post": [2, "b", "Deltoïdes postérieurs"],
  biceps: [1, "f", "Biceps"], brachial: [13, "f", "Brachial"], triceps: [5, "b", "Triceps"], abdos: [6, "f", "Abdominaux"], obliques: [14, "f", "Obliques"],
  dentele: [3, "f", "Dentelé"], quadriceps: [10, "f", "Quadriceps"], ischios: [11, "b", "Ischio-jambiers"], fessiers: [8, "b", "Fessiers"],
  mollets: [7, "b", "Mollets"], trapezes: [9, "b", "Trapèzes"], dorsaux: [12, "b", "Grands dorsaux"], lombaires: [16, "b", "Lombaires"]
};
const MUSCLES_DEFAUT = {
  tractions: { p: ["dorsaux", "biceps"], s: ["brachial", "trapezes"] }, "face-pull": { p: ["deltoides-post", "trapezes"], s: [] },
  pallof: { p: ["obliques", "abdos"], s: [] }, "split-squat": { p: ["quadriceps", "fessiers"], s: ["ischios"] },
  "dev-militaire": { p: ["deltoides-ant"], s: ["triceps", "trapezes"] }, rdl: { p: ["ischios", "fessiers"], s: ["lombaires"] },
  dips: { p: ["triceps", "pectoraux"], s: ["deltoides-ant"] }, "curl-inverse": { p: ["brachial"], s: ["biceps"] }, "releves-jambes": { p: ["abdos"], s: ["obliques"] }
};
/** Correspondance des noms de muscles des bibliothèques vers les zones de la carte. */
const VERS_ZONE = {
  chest: "pectoraux", "pectoralis major": "pectoraux", shoulders: "deltoides-ant", deltoid: "deltoides-ant", biceps: "biceps", "biceps brachii": "biceps",
  triceps: "triceps", "triceps brachii": "triceps", abdominals: "abdos", obliques: "obliques", quadriceps: "quadriceps", hamstrings: "ischios",
  "ischiocrural muscles": "ischios", glutes: "fessiers", "glutaeus maximus": "fessiers", calves: "mollets", gastrocnemius: "mollets", soleus: "mollets",
  traps: "trapezes", trapezius: "trapezes", "middle back": "trapezes", lats: "dorsaux", "latissimus dorsi": "dorsaux", "lower back": "lombaires", "erector spinae": "lombaires", forearms: "brachial"
};
const zoneName = (m) => (ZONES[VERS_ZONE[m]] || [0, "", m])[2].toLowerCase();
const musclesOf = (e) => (e && (e.muscles || MUSCLES_DEFAUT[e.id])) || { p: [], s: [] };
function musclesText(e) {
  const m = musclesOf(e), n = (k) => (ZONES[k] ? ZONES[k][2] : k);
  return [m.p.length ? `<b>Principaux :</b> ${m.p.map(n).join(", ")}` : "", m.s.length ? `<b>Secondaires :</b> ${m.s.map(n).join(", ")}` : ""].filter(Boolean).join(" · ");
}
/** Silhouettes de face et de dos, muscles principaux en rouge et secondaires en orange. */
function bodyMap(e, size = "md") {
  const m = musclesOf(e);
  const side = (sd) => {
    let lay = "";
    m.s.forEach((k) => { const z = ZONES[k]; if (z && z[1] === sd) lay += `<img src="img/muscles/secondary/muscle-${z[0]}.svg" alt="">`; });
    m.p.forEach((k) => { const z = ZONES[k]; if (z && z[1] === sd) lay += `<img src="img/muscles/main/muscle-${z[0]}.svg" alt="">`; });
    return `<span class="body"><img src="img/muscles/${sd === "f" ? "front" : "back"}.webp" alt="">${lay}</span>`;
  };
  const label = [...m.p, ...m.s].map((k) => (ZONES[k] ? ZONES[k][2] : k)).join(", ");
  return `<span class="bodymap ${size}" role="img" aria-label="Muscles travaillés : ${esc(label || "non renseignés")}">${side("f")}${side("b")}</span>`;
}
const imgId = (e) => { if (!e || e.image === "_aucune") return ""; return e.image || IMG_DEFAUT[e.id] || "_carte"; };
const isDessin = (id) => id.startsWith("ek");
function imgUrl(id, f) {
  if (id.startsWith("ek:")) { const n = id.slice(3); return DESSINS_LOCAUX.has(n) ? `img/dessins/${n}-${f}.svg` : `https://raw.githubusercontent.com/everkinetic/data/main/dist/svg/${n}-${f ? "tension" : "relaxation"}.svg`; }
  if (id.startsWith("ekpng:")) return `img/dessins/${id.slice(6)}-${f}.png`;
  return PHOTOS_LOCALES.has(id) ? `img/exos/${id}-${f}.jpg` : `https://raw.githubusercontent.com/yuhonas/free-exercise-db/main/exercises/${encodeURIComponent(id)}/${f}.jpg`;
}
/** Vignette : dessin ou photo animés (début et fin du mouvement), ou carte des muscles. */
function thumb(e, size = "sm", clickable = true) {
  const an = !e.image && animOf(e.id);
  if (an) {
    const im = `<img src="${esc(vignetteOf(an))}" alt="" loading="lazy" decoding="async">`;
    return clickable ? `<button type="button" class="thumb ${size} mannequin" data-act="fiche" data-exo="${esc(e.id)}" aria-label="Voir l'exécution : ${esc(e.nom)}">${im}</button>` : `<span class="thumb ${size} mannequin" aria-hidden="true">${im}</span>`;
  }
  const id = imgId(e);
  let inner, cls = "";
  if (id === "_carte") { inner = bodyMap(e, "fill"); cls = " carte"; }
  else if (id) { inner = `<img src="${imgUrl(id, 0)}" alt="" loading="lazy" decoding="async"><img class="f2" src="${imgUrl(id, 1)}" alt="" loading="lazy" decoding="async">`; cls = isDessin(id) ? " dessin" : ""; }
  else inner = `<span class="ph">${esc((e.nom || "?").slice(0, 2))}</span>`;
  return clickable ? `<button type="button" class="thumb ${size}${cls}" data-act="img-show" data-exo="${esc(e.id)}" aria-label="Voir l'exécution et les muscles : ${esc(e.nom)}">${inner}</button>` : `<span class="thumb ${size}${cls}" aria-hidden="true">${inner}</span>`;
}
let CATALOGUE = null;
async function catalogue() {
  if (!CATALOGUE) {
    const get = async (f, type) => { try { return (await (await fetch(f)).json()).map((c) => ({ ...c, type })); } catch (e) { return []; } };
    CATALOGUE = [...(await get("catalogue-dessins.json", "Dessin")), ...(await get("catalogue.json", "Photo"))];
  }
  return CATALOGUE;
}
function showExoImage(e) {
  const id = imgId(e);
  modal(e.nom, `${id && id !== "_carte" ? thumb(e, "lg", false) : ""}<div class="map-modal">${bodyMap(e, "lg")}<p class="small">${musclesText(e) || "Muscles non renseignés (à régler dans Progrès)."}</p></div>
    <p class="muted small">${e.min}–${e.max} reps · repos ${restLabel(e.repos)}${e.unite ? " · " + esc(e.unite) : ""}</p>`, [{ label: "Fermer", value: null }]);
}
async function pickImage(e) {
  const cat = await catalogue();
  const list = (q) => { const t = q.trim().toLowerCase(); return cat.filter((c) => !t || c.n.toLowerCase().includes(t) || c.m.some((m) => zoneName(m).includes(t) || m.includes(t))).slice(0, 50); };
  const row = (c) => `<button type="button" class="item" data-img="${esc(c.id)}">${thumb({ id: "_", nom: c.n, image: c.id }, "sm", false)}<span class="grow" style="text-align:left">${esc(c.n)}<span class="muted small" style="display:block">${c.type} · ${esc(c.m.map(zoneName).join(", "))}</span></span></button>`;
  const cur = cat.find((c) => c.id === imgId(e));
  const p = modal("Choisir une illustration", `<label class="field" for="img-q"><span>Rechercher (nom anglais ou muscle)</span><input id="img-q" value="${esc(cur ? cur.n : "")}" autocomplete="off" placeholder="squat, curl, pectoraux…"></label><div class="list" id="img-res" style="margin-top:10px"></div>`,
    [{ label: "Carte des muscles", cls: "secondary", value: "_carte" }, { label: "Sans image", cls: "secondary", value: "_aucune" }, { label: "Annuler", cls: "secondary", value: null }]);
  const root = $("#modal-root"), res = $("#img-res", root), q = $("#img-q", root);
  const draw = () => { res.innerHTML = list(q.value).map(row).join("") || '<p class="muted">Aucun résultat.</p>'; };
  q.addEventListener("input", draw); draw();
  return new Promise((resolve) => {
    p.then(resolve);
    res.addEventListener("click", (ev) => { const b = ev.target.closest("[data-img]"); if (b) { root.innerHTML = ""; resolve(b.dataset.img); } });
  });
}

// ============================================================ GitHub
const b64encode = (str) => { const bytes = new TextEncoder().encode(str); let bin = ""; for (let i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000)); return btoa(bin); };
const b64decode = (b64) => { const bin = atob(b64.replace(/\s/g, "")); const bytes = new Uint8Array(bin.length); for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i); return new TextDecoder().decode(bytes); };
const ghUrl = (path) => `https://api.github.com/repos/${encodeURIComponent(CFG.owner)}/${encodeURIComponent(CFG.repo)}/contents/${path}`;
const ghHeaders = () => ({ Authorization: `Bearer ${CFG.token.trim()}`, Accept: "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28" });
class GhError extends Error { constructor(status, msg) { super(msg); this.status = status; } }
function ghMessage(status) {
  if (status === 401) return "Jeton GitHub refusé (expiré ou mal copié).";
  if (status === 403) return "Le jeton n'a pas le droit d'écrire dans ce dépôt (permission Contents).";
  if (status === 404) return "Dépôt introuvable : vérifie le nom et que le jeton y a accès.";
  return `GitHub a répondu ${status}.`;
}
async function ghGet(path) {
  const r = await fetch(ghUrl(path) + `?ref=${encodeURIComponent(CFG.branch)}&t=${Date.now()}`, { headers: ghHeaders(), cache: "no-store" });
  if (r.status === 404) return null;
  if (!r.ok) throw new GhError(r.status, ghMessage(r.status));
  const j = await r.json();
  return { sha: j.sha, json: JSON.parse(b64decode(j.content || "")) };
}
/** Poids de corps : lu dans le dépôt du carnet nutrition (jours/AAAA-MM.json → days[date].weight), lecture seule. */
async function fetchPoids() {
  if (!CFG.token || !CFG.poidsAuto || !CFG.nutriRepo) return;
  const months = [0, 1].map((k) => { const d = new Date(); d.setDate(1); d.setMonth(d.getMonth() - k); return d.toISOString().slice(0, 7); });
  try {
    const found = {};
    for (const m of months) {
      const r = await fetch(`https://api.github.com/repos/${encodeURIComponent(CFG.owner)}/${encodeURIComponent(CFG.nutriRepo)}/contents/jours/${m}.json?t=${Date.now()}`, { headers: ghHeaders(), cache: "no-store" });
      if (r.status === 404 && m === months[1]) continue;
      if (r.status === 404) { const t = await fetch(`https://api.github.com/repos/${encodeURIComponent(CFG.owner)}/${encodeURIComponent(CFG.nutriRepo)}`, { headers: ghHeaders(), cache: "no-store" }); if (!t.ok) throw new GhError(404, "Le jeton n'a pas accès au carnet nutrition : ajoute ce dépôt au jeton (lecture)."); continue; }
      if (!r.ok) throw new GhError(r.status, r.status === 403 ? "Le jeton n'a pas accès au carnet nutrition : ajoute ce dépôt au jeton (lecture)." : ghMessage(r.status));
      const j = JSON.parse(b64decode((await r.json()).content || ""));
      Object.entries((j && j.days) || {}).forEach(([d, v]) => { if (v && num(v.weight) > 0) found[d] = num(v.weight); });
    }
    const merged = Object.fromEntries(POIDS.list); Object.assign(merged, found);
    POIDS.list = Object.entries(merged).sort((a, b) => a[0].localeCompare(b[0])).slice(-120);
    POIDS.maj = Date.now(); POIDS.err = "";
  } catch (e) { POIDS.err = e.message || "Carnet nutrition injoignable."; }
  lsSet(LS_KEYS.poids, POIDS);
}
async function ghPut(path, obj, sha, message) {
  const body = { message, content: b64encode(JSON.stringify(obj, null, 1) + "\n"), branch: CFG.branch };
  if (sha) body.sha = sha;
  const r = await fetch(ghUrl(path), { method: "PUT", headers: { ...ghHeaders(), "Content-Type": "application/json" }, body: JSON.stringify(body) });
  if (!r.ok) throw new GhError(r.status, r.status === 409 || r.status === 422 ? "conflit" : ghMessage(r.status));
  return r.json();
}
async function ghTest() {
  const r = await fetch(`https://api.github.com/repos/${encodeURIComponent(CFG.owner)}/${encodeURIComponent(CFG.repo)}`, { headers: ghHeaders(), cache: "no-store" });
  if (!r.ok) throw new GhError(r.status, ghMessage(r.status));
  const j = await r.json();
  if (j.permissions && j.permissions.push === false) throw new GhError(403, ghMessage(403));
  return j;
}

let syncTimer = null;
function scheduleSync(delay = 1200) { clearTimeout(syncTimer); syncTimer = setTimeout(sync, delay); }
function setSyncText(t, isErr = false) { UI.syncText = t; UI.syncErr = isErr; const el = $("#sync"); if (el) { el.textContent = t; el.classList.toggle("err", isErr); } }
function pendingCount() { return META.modIds.length + META.delIds.length + META.grMod.length + META.grDel.length + (META.dirtyProg ? 1 : 0); }

/** Sorties d'escalade : fichier à part (escalade.json), créé à la première sortie notée. Même principe de fusion que les séances. */
async function syncGrimpe() {
  const mod = META.grMod.slice(), del = META.grDel.slice();
  for (let attempt = 0; attempt < 3; attempt++) {
    const rg = await ghGet("escalade.json");
    if (!rg && !mod.length && !DB.grimpe.length) return;
    const map = new Map(((rg && rg.json.sorties) || []).map((g) => [g.id, g])), local = new Map(DB.grimpe.map((g) => [g.id, g]));
    (rg ? mod : [...local.keys()]).forEach((id) => { if (local.has(id)) map.set(id, local.get(id)); });
    del.forEach((id) => map.delete(id));
    META.grMod.filter((id) => !mod.includes(id)).forEach((id) => { if (local.has(id)) map.set(id, local.get(id)); });
    META.grDel.forEach((id) => map.delete(id));
    const merged = [...map.values()].sort((a, b) => (a.date || "").localeCompare(b.date || ""));
    if (mod.length || del.length || !rg) {
      try { await ghPut("escalade.json", { version: 1, sorties: merged }, rg && rg.sha, "Séances d'escalade"); }
      catch (e) { if (e.message === "conflit" && attempt < 2) continue; throw e; }
    }
    DB.grimpe = merged; META.grMod = META.grMod.filter((id) => !mod.includes(id)); META.grDel = META.grDel.filter((id) => !del.includes(id));
    return;
  }
}
/** Fusionne le carnet local et celui du dépôt, puis envoie les changements locaux. */
async function sync() {
  if (!CFG.token) { setSyncText(pendingCount() ? "Non synchronisé (pas de jeton GitHub)" : "Sur ce téléphone seulement", !!pendingCount()); return; }
  if (!navigator.onLine) { setSyncText(pendingCount() ? `${pendingCount()} modif. en attente (hors ligne)` : "Hors ligne"); return; }
  if (UI.syncing) { UI.syncAgain = true; return; }
  UI.syncing = true; setSyncText("Synchronisation…");
  const mod = META.modIds.slice(), del = META.delIds.slice(), progDirty = META.dirtyProg;
  try {
    for (let attempt = 0; attempt < 3; attempt++) {
      const [rs, rp] = await Promise.all([ghGet("seances.json"), ghGet("programmes.json")]);
      const map = new Map(((rs && rs.json.seances) || []).map((s) => [s.id, s]));
      const local = new Map(DB.seances.map((s) => [s.id, s]));
      mod.forEach((id) => { if (local.has(id)) map.set(id, local.get(id)); });
      del.forEach((id) => map.delete(id));
      // Les séances modifiées localement pendant l'envoi restent prioritaires.
      META.modIds.filter((id) => !mod.includes(id)).forEach((id) => { if (local.has(id)) map.set(id, local.get(id)); });
      const merged = [...map.values()].sort((a, b) => (a.date || "").localeCompare(b.date || "") || (a.num || 0) - (b.num || 0));
      try {
        if (mod.length || del.length || !rs) {
          const label = mod.length === 1 && local.get(mod[0]) ? `Séance ${local.get(mod[0]).num} du ${local.get(mod[0]).date}` : del.length ? "Suppression de séance" : "Mise à jour du carnet";
          await ghPut("seances.json", { version: 1, seances: merged }, rs && rs.sha, label);
        }
        if (progDirty || !rp) await ghPut("programmes.json", { version: 1, exercices: DB.exercices, programmes: DB.programmes }, rp && rp.sha, "Programmes et exercices");
        else if (rp && rp.json && !META.dirtyProg) { DB.exercices = rp.json.exercices || DB.exercices; DB.programmes = rp.json.programmes || DB.programmes; }
      } catch (e) { if (e.message === "conflit" && attempt < 2) continue; throw e; }
      DB.seances = merged;
      META.modIds = META.modIds.filter((id) => !mod.includes(id));
      META.delIds = META.delIds.filter((id) => !del.includes(id));
      if (progDirty) META.dirtyProg = false;
      saveDB();
      await syncGrimpe();
      META.lastSync = Date.now(); META.lastError = "";
      break;
    }
    saveDB();
    setSyncText("Synchronisé " + new Date(META.lastSync).toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" }));
    if (Date.now() - (POIDS.maj || 0) > 3 * 3600e3) await fetchPoids();
    if (!CFG.exemples15) ajouterExemples();
    if (UI.route !== "seance" && UI.route !== "programme" && UI.route !== "exercice-edit") render();
  } catch (e) {
    META.lastError = e.message || "Erreur réseau"; saveDB();
    setSyncText(e instanceof GhError ? e.message : "Réseau indisponible, nouvel essai plus tard", true);
  }
  UI.syncing = false;
  if (UI.syncAgain) { UI.syncAgain = false; scheduleSync(300); }
}
function markSeance(id) { if (!META.modIds.includes(id)) META.modIds.push(id); META.delIds = META.delIds.filter((x) => x !== id); saveDB(); scheduleSync(); }
function markSeanceDeleted(id) { META.modIds = META.modIds.filter((x) => x !== id); if (!META.delIds.includes(id)) META.delIds.push(id); saveDB(); scheduleSync(); }
function markProg() { META.dirtyProg = true; saveDB(); scheduleSync(); }

// ============================================================ Minuteur de repos
const T = { end: 0, total: 0, running: false, buzzed: false, ctx: null, oscs: [], wake: null, notifTimer: null, label: "" };
function audioCtx() {
  try { if (!T.ctx) T.ctx = new (window.AudioContext || window.webkitAudioContext)(); if (T.ctx.state === "suspended") T.ctx.resume(); } catch (e) { T.ctx = null; }
  return T.ctx;
}
function cancelBeeps() { T.oscs.forEach((o) => { try { o.stop(); } catch (e) {} }); T.oscs = []; }
function scheduleBeeps(sec) {
  cancelBeeps();
  if (!CFG.son) return;
  const ctx = audioCtx(); if (!ctx) return;
  const start = ctx.currentTime + Math.max(0, sec);
  cloche(ctx, start); cloche(ctx, start + 0.38);
}
/** Coup de cloche de ring : partiels inharmoniques d'une cloche métallique, attaque franche, longue résonance. */
function cloche(ctx, t0) {
  if (t0 < ctx.currentTime - 0.01) return;
  const f = 880, parts = [[1, 0.32, 2.2], [2.76, 0.18, 1.4], [5.4, 0.1, 0.9], [8.93, 0.06, 0.5], [1.5, 0.08, 1.6]];
  const out = ctx.createGain(); out.gain.value = 0.9; out.connect(ctx.destination);
  parts.forEach(([m, a, d]) => {
    const o = ctx.createOscillator(), g = ctx.createGain();
    o.type = "sine"; o.frequency.value = f * m;
    g.gain.setValueAtTime(0.0001, t0); g.gain.exponentialRampToValueAtTime(a, t0 + 0.004); g.gain.exponentialRampToValueAtTime(0.0001, t0 + d);
    o.connect(g).connect(out); o.start(t0); o.stop(t0 + d + 0.05); T.oscs.push(o);
  });
}
async function wakeLock(on) {
  try {
    if (on && "wakeLock" in navigator && !T.wake) { T.wake = await navigator.wakeLock.request("screen"); T.wake.addEventListener("release", () => { T.wake = null; }); }
    if (!on && T.wake) { await T.wake.release(); T.wake = null; }
  } catch (e) { T.wake = null; }
}
function scheduleNotif(sec) {
  clearTimeout(T.notifTimer);
  if (!("Notification" in window) || Notification.permission !== "granted") return;
  T.notifTimer = setTimeout(async () => {
    if (!document.hidden) return;
    try { const reg = await navigator.serviceWorker.ready; reg.showNotification("Repos terminé", { body: T.label.replace(/<[^>]+>/g, ""), tag: "repos", renotify: true, vibrate: [300, 150, 300, 150, 500], icon: "icons/icon-192.png" }); } catch (e) {}
  }, sec * 1000);
}
// ---- Appli Android : notification programmée par Android, qui sonne et vibre même écran verrouillé.
function nativeLN() {
  if (!NATIVE) return null;
  try { return (window.Capacitor.Plugins && window.Capacitor.Plugins.LocalNotifications) || window.Capacitor.registerPlugin("LocalNotifications"); } catch (e) { return null; }
}
const NAT = { ready: false, exact: null, perm: "?", pending: null, error: "" };
async function nativeSetup() {
  const ln = nativeLN(); if (!ln || NAT.ready) return;
  try {
    await ln.createChannel({ id: "repos", name: "Fin du repos", description: "Sonne et vibre à la fin du temps de repos", importance: 5, visibility: 1, vibration: true });
    await ln.createChannel({ id: "seance", name: "Séance en cours", description: "Exercice et série en cours, avec le bouton Série faite", importance: 2, visibility: 1, vibration: false });
    if (ln.registerActionTypes) await ln.registerActionTypes({ types: [{ id: "SEANCE", actions: [{ id: "fait", title: "Série faite" }] }] });
    if (!NAT.listener && ln.addListener) {
      NAT.listener = true;
      ln.addListener("localNotificationActionPerformed", (ev) => { if (ev.actionId === "fait") markNextSet(); else if (DRAFT) location.hash = "#seance"; });
    }
    let p = await ln.checkPermissions(); if (p.display !== "granted") p = await ln.requestPermissions();
    NAT.perm = p.display;
    if (ln.checkExactNotificationSetting) { const ex = await ln.checkExactNotificationSetting(); NAT.exact = ex.exact_alarm === "granted"; }
    NAT.ready = true; NAT.error = "";
  } catch (e) { NAT.error = (e && e.message) || String(e); }
}
async function nativeSchedule(sec) {
  const ln = nativeLN(); if (!ln) return;
  try {
    await ln.cancel({ notifications: [{ id: 1 }] });
    if (sec <= 0) return;
    await ln.schedule({ notifications: [{ id: 1, title: "Repos terminé", body: T.label.replace(/<[^>]+>/g, "") || "C'est reparti", channelId: "repos", schedule: { at: new Date(Date.now() + sec * 1000), allowWhileIdle: true } }] });
    const pend = await ln.getPending(); NAT.pending = pend && pend.notifications ? pend.notifications.length : null; NAT.error = "";
  } catch (e) { NAT.error = (e && e.message) || String(e); }
}
async function nativeCancel() { const ln = nativeLN(); if (!ln) return; try { await ln.cancel({ notifications: [{ id: 1 }] }); if (ln.removeAllDeliveredNotifications) await ln.removeAllDeliveredNotifications(); } catch (e) {} }
/** Notification permanente de la séance (appli Android) : exercice et série en cours, bouton « Série faite ». */
let ongoingTimer = null;
function updateOngoing() {
  if (!NATIVE) return;
  clearTimeout(ongoingTimer);
  ongoingTimer = setTimeout(async () => {
    const ln = nativeLN(); if (!ln) return;
    try {
      if (!DRAFT) { await ln.cancel({ notifications: [{ id: 2 }] }); return; }
      const cur = currentSet(), st = draftStats();
      let title = `Séance ${DRAFT.num} · ${st.sets} séries faites`, body = "Toutes les séries sont faites : termine la séance.";
      if (cur) {
        const X = DRAFT.exercices[cur.xi], e = exo(X.exo), z = X.series[cur.si];
        title = `${X.bloc ? X.bloc + " · " : ""}${e.nom}`;
        body = `Série ${cur.si + 1}/${X.series.length} · ${vLabel(num(z[vKey(e)]), e)} · ${kgLabel(z.kg, e)}`;
        if (T.running && T.end > Date.now()) body += ` · repos jusqu'à ${new Date(T.end).toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit", second: "2-digit" })}`;
      }
      await ln.schedule({ notifications: [{ id: 2, title, body, channelId: "seance", ongoing: true, autoCancel: false, actionTypeId: "SEANCE" }] });
    } catch (e) { NAT.error = (e && e.message) || String(e); }
  }, 300);
}
// Dans l'appli Android, le bip de la page sert aussi de secours tant que l'appli est à l'écran.
function scheduleAlert(sec) { scheduleBeeps(sec); if (NATIVE) { if (document.hidden) nativeSchedule(sec); else nativeCancel(); } else scheduleNotif(sec); }
function cancelAlert() { cancelBeeps(); if (NATIVE) nativeCancel(); else clearTimeout(T.notifTimer); }

// ---- Effort chronométré (gainage) ou intervalles (poutre) : phases enchaînées, bip à chaque changement.
const SEQ = { on: false, phases: [], start: 0, total: 0, onDone: null, idx: -1, xi: null };
function beepAt(t0, freq, len) {
  const ctx = T.ctx; if (!ctx || !CFG.son || t0 < ctx.currentTime - 0.01) return;
  const o = ctx.createOscillator(), g = ctx.createGain();
  o.type = "square"; o.frequency.value = freq;
  g.gain.setValueAtTime(0.0001, t0); g.gain.exponentialRampToValueAtTime(0.22, t0 + 0.02); g.gain.exponentialRampToValueAtTime(0.0001, t0 + len);
  o.connect(g).connect(ctx.destination); o.start(t0); o.stop(t0 + len + 0.05); T.oscs.push(o);
}
function phasesFor(e, z) {
  const ph = [{ sec: 3, label: "Prépare-toi…", work: false }];
  if (isTemps(e)) ph.push({ sec: Math.max(1, num(z.sec)), label: `Tiens bon : ${num(z.sec)} s`, work: true });
  else { const n = Math.max(1, num(z.reps)); for (let i = 0; i < n; i++) { ph.push({ sec: Math.max(1, num(e.travail) || 7), label: `Suspension ${i + 1}/${n}`, work: true }); if (i < n - 1) ph.push({ sec: Math.max(1, num(e.pause) || 3), label: "Pause", work: false }); } }
  return ph;
}
function startSequence(phases, onDone, xi = null) {
  stopTimer(); cancelBeeps(); const ctx = audioCtx();
  Object.assign(SEQ, { on: true, phases, start: Date.now(), onDone, xi, idx: -1, total: phases.reduce((t, p) => t + p.sec, 0) });
  if (ctx) { let t = ctx.currentTime + 0.05; phases.forEach((p) => { beepAt(t, p.work ? 1320 : 660, 0.15); t += p.sec; }); beepAt(t, 1320, 0.6); }
  $("#timer").hidden = false; $("#timer").classList.add("seq"); document.body.classList.add("timing");
  $("[data-act=t-minus]").textContent = "Annuler"; $("[data-act=t-plus]").hidden = true;
  tickTimer();
}
function endSequence(validate) {
  SEQ.on = false; cancelBeeps(); $("#timer").classList.remove("seq", "work");
  $("[data-act=t-minus]").textContent = "−15"; $("[data-act=t-plus]").hidden = false;
  const cb = SEQ.onDone; SEQ.onDone = null;
  if (validate && cb) cb(); else { $("#timer").hidden = true; document.body.classList.remove("timing"); }
}
function tickSequence() {
  const el = (Date.now() - SEQ.start) / 1000;
  if (el >= SEQ.total) { try { navigator.vibrate && navigator.vibrate(500); } catch (e) {} return endSequence(true); }
  let acc = 0, i = 0; while (i < SEQ.phases.length - 1 && acc + SEQ.phases[i].sec <= el) { acc += SEQ.phases[i].sec; i++; }
  const ph = SEQ.phases[i], left = Math.ceil(acc + ph.sec - el);
  if (i !== SEQ.idx) { SEQ.idx = i; try { navigator.vibrate && navigator.vibrate(ph.work ? 120 : 60); } catch (e) {} }
  $("#t-time").textContent = "0:" + String(left).padStart(2, "0");
  $("#t-bar").style.width = Math.max(0, Math.min(100, ((acc + ph.sec - el) / ph.sec) * 100)) + "%";
  $("#t-next").innerHTML = `<b>${esc(ph.label)}</b> · OK pour arrêter et valider la série`;
  $("#timer").classList.toggle("work", !!ph.work);
}

function startTimer(sec, label) {
  T.total = sec; T.end = Date.now() + sec * 1000; T.running = true; T.buzzed = false; T.effort = false; T.label = label;
  scheduleAlert(sec);
  $("#timer").hidden = false; $("#timer").classList.remove("over"); document.body.classList.add("timing");
  $("#t-next").innerHTML = label;
  tickTimer(); updateOngoing();
}
function adjustTimer(delta) {
  if (!T.running) return;
  T.end += delta * 1000; T.total = Math.max(1, T.total + delta);
  const left = (T.end - Date.now()) / 1000;
  if (left > 0) { T.buzzed = false; T.effort = false; $("#timer").classList.remove("over"); $("#t-next").innerHTML = T.label; scheduleAlert(left); } else cancelAlert();
  tickTimer();
}
function stopTimer() { const was = T.running; T.running = false; cancelAlert(); $("#timer").hidden = true; document.body.classList.remove("timing"); if (was) updateOngoing(); }
function tickTimer() {
  if (SEQ.on) return tickSequence();
  if (!T.running) return;
  const left = Math.round((T.end - Date.now()) / 1000), a = Math.abs(left);
  // Repos fini : le minuteur devient le chrono de la série en cours (il compte en positif).
  $("#t-time").textContent = Math.floor(a / 60) + ":" + String(a % 60).padStart(2, "0");
  $("#t-bar").style.width = left <= 0 ? "100%" : Math.max(0, Math.min(100, (left / T.total) * 100)) + "%";
  if (left <= 0 && !T.effort) { T.effort = true; $("#t-next").innerHTML = `<b>Série en cours</b> · ${T.label.replace(/^Ensuite : /, "")} · OK quand elle est faite`; }
  if (left <= 0 && !T.buzzed) { T.buzzed = true; $("#timer").classList.add("over"); if (UI.focusPending) { UI.focusPending = false; focusCurrent(); } try { navigator.vibrate && navigator.vibrate([300, 150, 300, 150, 500]); } catch (e) {} }
}
setInterval(() => { tickTimer(); tickChrono(); }, 250);
document.addEventListener("visibilitychange", () => {
  if (!document.hidden && DRAFT) wakeLock(true);
  // Appli Android : la notification de fin de repos ne sert que si l'appli n'est plus à l'écran.
  if (NATIVE && T.running) { const left = (T.end - Date.now()) / 1000; if (document.hidden && left > 1) nativeSchedule(left); else if (!document.hidden) nativeCancel(); }
});

// ============================================================ Séance en cours
/** Barre utilisée par l'exercice, d'après son nom (null pour les haltères, la poulie et le poids du corps). */
function barreDe(e) {
  if ((e.mode || "charge") !== "charge" || paire(e) || !/\bbarre\b/i.test(e.nom)) return null;
  const ez = /\bEZ\b/i.test(e.nom);
  return CFG.barres.find((b) => /\bEZ\b/i.test(b.nom) === ez) || null;
}
/** Disques à mettre de chaque côté pour s'approcher de la charge sans la dépasser. */
function disquesPour(kg, barre) {
  let rest = (num(kg) - barre) / 2; const l = [];
  CFG.disques.map(num).filter((d) => d > 0).sort((a, b) => b - a).forEach((d) => { while (rest >= d - 1e-9) { l.push(d); rest = Math.round((rest - d) * 1000) / 1000; } });
  return { l, kg: barre + 2 * l.reduce((t, d) => t + d, 0) };
}
/** Séries d'échauffement calculées d'après la charge du jour : barre vide, puis environ 60 % et 80 %, avec des charges réellement montables. */
function echauffement(e, kg) {
  kg = num(kg);
  const b = barreDe(e), out = [];
  const ajoute = (k, reps, txt) => { if (k > 0 && k < kg * 0.93 && (!out.length || k - out[out.length - 1].kg >= (b ? 4 : 1))) out.push({ kg: Math.round(k * 100) / 100, reps, txt }); };
  if (isCorps(e) || kg <= 0) return out;
  if (b) {
    const B = num(b.poids), m = (f) => disquesPour(kg * f, B), t = (d) => `${d.l.map((x) => fmt(x)).join(" + ")} par côté`;
    ajoute(B, kg > B * 1.3 ? 10 : 6, "barre vide");
    if (kg >= B * 2) { const c = m(0.6), d = m(0.8); if (c.l.length) ajoute(c.kg, 5, t(c)); if (d.l.length) ajoute(d.kg, 3, t(d)); }
    else if (kg >= B * 1.35) { const c = m(0.85); if (c.l.length) ajoute(c.kg, 4, t(c)); }
  } else {
    const p = pas(e), m = (f) => Math.round((kg * f) / p) * p;
    ajoute(m(0.5), 8, ""); if (kg >= 12) ajoute(m(0.75), 4, "");
  }
  return out;
}
const draftMode = () => (DRAFT && DRAFT.reprise ? "reprise" : !!(DRAFT && DRAFT.decharge));
/** Jours depuis la dernière séance enregistrée (null s'il n'y en a pas). */
function joursPause() {
  const d = DB.seances.map((s) => s.date || "").sort().pop();
  return d ? Math.round((new Date(todayISO()) - new Date(d)) / 86400000) : null;
}
const PAUSE_REPRISE = 10;
function newDraftExo(exoId, bloc, n, decharge, depart, recalage) {
  const s = suggest(exoId, n, { decharge, depart, recalage }), e = exo(exoId);
  return { exo: exoId, bloc: bloc || "", ...(depart ? { depart } : {}), ...(recalage ? { recalage } : {}), difficulte: null, note: "", saute: false, series: Array.from({ length: s.n }, () => ({ t: "T", kg: s.kg, [vKey(e)]: s.reps, ok: false })) };
}
function startSeance(progId, decharge = false) {
  const p = DB.programmes.find((x) => x.id === progId);
  if (!p) return;
  DRAFT = { id: uid(), num: nextNum(), programme: p.id, nomProgramme: p.nom, date: todayISO(), debut: Date.now(), decharge: decharge === true, reprise: decharge === "reprise", exercices: p.items.map((it) => newDraftExo(it.exo, it.bloc, it.series, decharge, it.depart, it.recalage)) };
  saveDraft(); askNotifications(); wakeLock(true);
  location.hash = "#seance";
}
/** Prochaine série à faire : celle qu'indique le minuteur, sinon la première non cochée. */
function currentSet() {
  if (!DRAFT) return null;
  const xs = DRAFT.exercices, free = (i) => xs[i] && !xs[i].saute && xs[i].series.some((z) => !z.ok);
  let xi = DRAFT.nextXi;
  if (!free(xi)) xi = xs.findIndex((x, i) => free(i));
  if (xi < 0 || xi === undefined || xi === null) return null;
  return { xi, si: xs[xi].series.findIndex((z) => !z.ok) };
}
function validateSet(xi, si) {
  if (!DRAFT || !DRAFT.exercices[xi]) return;
  const X = DRAFT.exercices[xi], z = X.series[si], e = exo(X.exo);
  z.ok = true;
  // Exercice terminé sans difficulté notée : on le signale dès qu'on passe à un autre exercice.
  const oublis = DRAFT.exercices.filter((q, i) => i !== xi && !q.saute && !q.diffSignalee && q.series.length && q.series.every((t) => t.ok) && !diffOf(q));
  if (oublis.length) { oublis.forEach((q) => { q.diffSignalee = true; }); setTimeout(() => toast(`Difficulté non notée : ${oublis.map((q) => exo(q.exo).nom).join(", ")}`), 300); }
  const nx = nextAfter(xi);
  DRAFT.nextXi = nx ? nx.i : null;
  saveDraft();
  // On change d'exercice : l'écran ira sur le suivant après la note des reps en réserve, ou à la fin du repos.
  UI.focusPending = !!(nx && nx.i !== xi);
  // Les reps en réserve sont demandées juste après la série, puis repliées.
  UI.rirOpen = z.t !== "E" && !isTemps(e) && !isInter(e) && z.rir === undefined ? xi + "-" + si : null;
  if (UI.focusPending && (z.t === "E" || isTemps(e) || isInter(e))) { UI.focusPending = false; setTimeout(() => focusCurrent(), 700); }
  { const sc = window.scrollY; render(); window.scrollTo(0, sc); }
  const label = nx ? `Ensuite : <b>${esc(nx.x.bloc ? nx.x.bloc + " · " : "")}${esc(exo(nx.x.exo).nom)}</b>, série ${nx.x.series.findIndex((q) => !q.ok) + 1}` : "Toutes les séries sont faites : termine la séance.";
  startTimer(z.t === "E" ? Math.min(60, num(e.repos) || 60) : num(e.repos) || 90, label);
  montrerReserve();
}
/** Amène à la carte de l'exercice à faire, ou à la carte de fin quand toutes les séries sont cochées. */
function focusCurrent(smooth = true) {
  if (UI.route !== "seance" || !DRAFT) return;
  const c = currentSet();
  scrollToExo(c ? c.xi : DRAFT.exercices.length, smooth);
}
/** Barre du minuteur touchée : on va à l'exercice annoncé (ou à celui dont le chrono d'effort tourne), sans toucher au minuteur. */
function allerAuProchain() {
  if (!DRAFT) return;
  UI.focusPending = false;
  if (UI.route !== "seance") { location.hash = "#seance"; return; }
  if (SEQ.on && DRAFT.exercices[SEQ.xi]) scrollToExo(SEQ.xi); else focusCurrent();
}
/** Remonte la page si la question des reps en réserve est cachée par le minuteur. */
function montrerReserve() {
  const l = document.querySelector("tr.rir-row"); if (!l) return;
  const bas = ($("#timer").hidden ? $("#nav") : $("#timer")).getBoundingClientRect().top || window.innerHeight, d = l.getBoundingClientRect().bottom + 12 - bas;
  if (window.innerWidth < 1000 && d > 0) window.scrollBy({ top: d, behavior: "smooth" });
}
/** Fait glisser les cartes jusqu'à celle d'un exercice (l'indice qui suit le dernier exercice est la carte de fin). */
function scrollToExo(xi, smooth = true) {
  const d = $("#cartes"); if (!d || !d.children[xi]) return;
  const x = xi * d.clientWidth;
  if (Math.abs(d.scrollLeft - x) < 2) { window.scrollTo({ top: 0, behavior: smooth ? "smooth" : "auto" }); return; }
  carteCible = xi; marquerCarte(xi, smooth);
  hauteurCartes(Math.min(xi, carteVisible(d)), Math.max(xi, carteVisible(d)));
  d.scrollTo({ left: x, behavior: smooth ? "smooth" : "instant" });
}
function markNextSet() { const c = currentSet(); if (c) { audioCtx(); validateSet(c.xi, c.si); } }
function askNotifications() { if (NATIVE) { nativeSetup(); return; } try { if ("Notification" in window && Notification.permission === "default") Notification.requestPermission(); } catch (e) {} }
function prevSetsOf(exoId) { const h = historyOf(exoId); return h.length ? h[h.length - 1].x.series || [] : []; }
/** Série de la dernière séance à mettre en face : même type (échauffement ou travail) et même rang. */
function serieAvant(prev, series, si) {
  const t = series[si].t === "E", rang = series.slice(0, si).filter((z) => (z.t === "E") === t).length;
  return prev.filter((z) => (z.t === "E") === t)[rang];
}
function nextAfter(xi) {
  const xs = DRAFT.exercices;
  // Échauffement en cours : on reste sur l'exercice, même dans un superset.
  if (!xs[xi].saute && xs[xi].series.some((z) => z.t === "E" && !z.ok)) return { x: xs[xi], i: xi };
  const group = (b) => (/^[A-Z]\d/.test(b) ? b.charAt(0) : b || "_" + Math.random());
  const left = (x) => x.series.some((s) => !s.ok);
  const g = group(xs[xi].bloc);
  const inGroup = xs.map((x, i) => ({ x, i })).filter((o) => group(o.x.bloc) === g && !o.x.saute);
  const pos = inGroup.findIndex((o) => o.i === xi);
  for (let k = 1; k <= inGroup.length; k++) { const c = inGroup[(pos + k) % inGroup.length]; if (left(c.x)) return c; }
  for (let i = 0; i < xs.length; i++) if (!xs[i].saute && left(xs[i])) return { x: xs[i], i };
  return null;
}
function draftStats() {
  let sets = 0, vol = 0;
  DRAFT.exercices.forEach((x) => { const e = exo(x.exo); x.series.forEach((s) => { if (s.ok) { sets++; if (s.t !== "E" && hasE1rm(e)) vol += effLoad(s.kg, e) * num(s.reps); } }); });
  return { sets, vol };
}
function tickChrono() { const el = $("#chrono"); if (el && DRAFT) el.textContent = dur((Date.now() - DRAFT.debut) / 1000); }

/** Place les séries d'échauffement calculées avant les séries de travail (une seule à 50 % si rien n'est calculable). */
function ajouterEchauffement(X) {
  const e = exo(X.exo), k = vKey(e), f = X.series.find((z) => z.t !== "E") || { kg: 0, [k]: 8 };
  let l = echauffement(e, Math.max(0, ...X.series.filter((z) => z.t !== "E").map((z) => num(z.kg)))).map((z) => ({ t: "E", kg: z.kg, [k]: z.reps, ok: false }));
  if (!l.length) l = [{ t: "E", kg: isCorps(e) ? num(f.kg) : Math.round(num(f.kg) * 0.5), [k]: Math.max(isTemps(e) ? 10 : 1, Math.round(num(f[k]) / 2)), ok: false }];
  X.series = l.concat(X.series.filter((z) => z.t !== "E" || z.ok)); UI.rirOpen = null;
}
/** Note épinglée : elle reste affichée à chaque séance, contrairement à la remarque du jour. */
async function epingler(id) {
  const e = DB.exercices.find((q) => q.id === id); if (!e) return;
  let v = e.epingle || "";
  const m = modal(`Note épinglée : ${e.nom}`, `<p class="muted small">Elle s'affiche à chaque séance, au-dessus des séries. Par exemple : réglage du rack, prise, point de technique.</p><textarea class="note" id="ep-t" rows="4" maxlength="400" aria-label="Note épinglée">${esc(v)}</textarea>`, [{ label: "Annuler", cls: "secondary", value: false }, { label: "Enregistrer", value: true }]);
  const t = $("#ep-t"); t.addEventListener("input", () => { v = t.value; }); t.focus({ preventScroll: true });
  if ((await m) !== true) return;
  v = v.trim(); if (v) e.epingle = v; else delete e.epingle;
  markProg(); toast(v ? "Note épinglée." : "Note retirée.");
  const sc = window.scrollY; render(); window.scrollTo(0, sc);
}
const epingleHtml = (e) => (e.epingle ? `<button type="button" class="epingle" data-act="epingle" data-exo="${esc(e.id)}" aria-label="Modifier la note épinglée"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 3h6l-1 6 4 4v2h-5v6h-2v-6H6v-2l4-4z"/></svg><span>${esc(e.epingle)}</span></button>` : "");

function finishPreview() {
  const done = DRAFT.exercices.filter((x) => !x.saute).map((x) => {
    const e = exo(x.exo), k = vKey(e);
    return { exo: x.exo, bloc: x.bloc, difficulte: x.difficulte, note: x.note || "", series: x.series.filter((z) => z.ok).map((z) => { const o = { t: z.t, kg: num(z.kg), [k]: num(z[k]) }; if (z.rir !== undefined && z.rir !== null) o.rir = num(z.rir); return o; }) };
  }).filter((x) => x.series.length);
  const seance = { id: DRAFT.id, num: DRAFT.num, date: DRAFT.date, programme: DRAFT.programme, debut: new Date(DRAFT.debut).toISOString(), duree: Math.round((Date.now() - DRAFT.debut) / 1000), pc: poidsActuel(), exercices: done };
  if (DRAFT.decharge) seance.decharge = true;
  if (DRAFT.reprise) seance.reprise = true;
  const others = DB.seances.filter((s) => s.id !== seance.id);
  const records = [];
  done.forEach((x) => {
    const e = exo(x.exo), before = bestOf(x.exo, others);
    if (!historyOf(x.exo, others).length) return;
    const now = bestOf(x.exo, [seance]);
    if (hasE1rm(e) && now.e1rm > before.e1rm + 0.01) records.push(`${e.nom} : 1RM estimé ${fmt(now.e1rm, 1)} kg`);
    else if (now.maxKg > before.maxKg) records.push(`${e.nom} : charge max ${kgLabel(now.maxKg, e)}`);
    else if (!hasE1rm(e) && now.score > before.score + 0.01) records.push(`${e.nom} : meilleure performance`);
  });
  return { seance, records, missing: DRAFT.exercices.filter((x) => !x.saute && x.series.some((s) => s.ok) && !diffOf(x)).map((x) => exo(x.exo).nom) };
}
async function finishSeance() {
  // Séries non cochées : on les montre avant d'enregistrer, pour éviter un oubli.
  const nonCoch = [];
  DRAFT.exercices.forEach((x, xi) => {
    const e = exo(x.exo); let wn = 0;
    const l = [];
    x.series.forEach((z, si) => { const lab = z.t === "E" ? "échauff." : "série " + ++wn; if (!z.ok) l.push({ si, txt: `${lab} : ${kgLabel(z.kg, e)} × ${vLabel(num(z[vKey(e)]), e)}` }); });
    if (x.saute) nonCoch.push({ xi, nom: e.nom, bloc: x.bloc, saute: true, l });
    else if (l.length) nonCoch.push({ xi, nom: e.nom, bloc: x.bloc, l });
  });
  if (nonCoch.length && !UI.finishVu) {
    const body = `<p>Ces séries ne sont pas cochées : elles ne seront <b>pas enregistrées</b>.</p><div class="list">${nonCoch.map((n) => `<div class="item nc"><div class="grow"><b>${n.bloc ? esc(n.bloc) + " · " : ""}${esc(n.nom)}</b>${n.saute ? ' <span class="muted small">(exercice passé)</span>' : ""}<div class="muted small">${n.l.map((q) => esc(q.txt)).join("<br>")}</div></div></div>`).join("")}</div>`;
    const r = await modal("Séries non cochées", body, [{ label: "Revenir à la séance", cls: "secondary", value: "retour" }, { label: "Tout cocher", cls: "secondary", value: "cocher" }, { label: "Continuer sans elles", value: "ok" }], "large");
    if (r === "retour" || r === undefined) { const first = nonCoch.find((n) => !n.saute); if (first) { DRAFT.nextXi = first.xi; setTimeout(() => focusCurrent(), 60); } return; }
    if (r === "cocher") { nonCoch.forEach((n) => { if (!n.saute) n.l.forEach((q) => { DRAFT.exercices[n.xi].series[q.si].ok = true; }); }); saveDraft(); render(); }
    UI.finishVu = true;
    try { return await finishSeance(); } finally { UI.finishVu = false; }
  }
  const { seance, records, missing } = finishPreview();
  if (!seance.exercices.length) { await modal("Aucune série validée", "<p>Coche au moins une série avant de terminer la séance.</p>", [{ label: "OK", value: false }]); return; }
  let body = `<p><b>${seance.exercices.length}</b> exercices · <b>${seance.exercices.reduce((t, x) => t + x.series.length, 0)}</b> séries · ${dur(seance.duree)} · volume ${fmt(seanceVolume(seance), 0)} kg</p>`;
  if (records.length) body += `<p><span class="pr">Records</span> ${records.map(esc).join(" · ")}</p>`;
  if (missing.length) body += `<p class="warn"><b>Difficulté ressentie non notée</b> pour : ${missing.map(esc).join(", ")}. La prochaine proposition supposera une difficulté de 3.</p>`;
  if (!nonCoch.length) body += `<p class="muted small">Toutes les séries sont cochées.</p>`;
  const ok = await modal(`Terminer la séance ${seance.num} ?`, body, [...(missing.length ? [{ label: "Noter la difficulté", cls: "secondary", value: "diff" }] : []), { label: "Continuer", cls: "secondary", value: false }, { label: missing.length ? "Enregistrer quand même" : "Enregistrer", value: true }]);
  if (ok === "diff") { const xi = DRAFT.exercices.findIndex((x) => !x.saute && x.series.some((z) => z.ok) && !diffOf(x)); if (xi >= 0) setTimeout(() => scrollToExo(xi), 60); return; }
  if (ok !== true) return;
  DB.seances = DB.seances.filter((s) => s.id !== seance.id).concat([seance]);
  if (SEQ.on) endSequence(false);
  DRAFT = null; saveDraft(); saveDB(); markSeance(seance.id); stopTimer(); wakeLock(false);
  toast(records.length ? `Séance enregistrée, ${records.length} record${records.length > 1 ? "s" : ""} !` : "Séance enregistrée.");
  location.hash = "#historique/" + seance.id;
}

// ============================================================ Fiches d'exercice (planches dessinées + consignes)
let FICHES = null;
async function chargerFiches() {
  if (FICHES) return FICHES;
  try { FICHES = await (await fetch("fiches/fiches.json")).json(); } catch (e) { FICHES = {}; }
  return FICHES;
}
const hasFiche = (id) => !!(FICHES && FICHES[id]);
/** Animation 3D de l'exercice (boucle WebP) et sa vignette fixe, si elles existent. */
const animOf = (id) => (FICHES && FICHES[id] && FICHES[id].anim) || "";
const vignetteOf = (anim) => anim.replace(/\.webp$/, "-v.webp");
/** Illustration de la fiche : animation, avec image fixe si le téléphone demande moins de mouvements, sinon l'ancien dessin. */
function ficheImage(id) {
  const f = FICHES[id], alt = `Exécution et muscles sollicités : ${esc(f.principaux.join(", "))}`;
  if (f.anim) return `<figure class="anim"><picture><source media="(prefers-reduced-motion: reduce)" srcset="${esc(vignetteOf(f.anim))}"><img src="${esc(f.anim)}" width="640" height="640" alt="${alt}"></picture></figure>`;
  return `<figure class="rendu"><img src="${esc(f.dessin || `fiches/svg/${id}-mouvement.svg`)}" alt="${alt}" loading="lazy"></figure>`;
}
function ficheTechnique(id) {
  const f = FICHES && FICHES[id], e = exo(id);
  if (!f) return `<div class="fiche">${thumb(e, "lg", false)}<p>${musclesText(e) || "Pas encore de fiche pour cet exercice."}</p></div>`;
  const li = (a) => a.map((x) => `<li>${esc(x)}</li>`).join("");
  return `<div class="fiche">
    ${ficheImage(id)}
    <p class="fiche-muscles"><span class="pastille p" aria-hidden="true"></span><b>Principaux :</b> ${esc(f.principaux.join(", "))}<br><span class="pastille s" aria-hidden="true"></span><b>Secondaires :</b> ${esc(f.secondaires.join(", "))}</p>
    <h4>Position de départ</h4><p>${esc(f.depart)}</p>
    <h4>Exécution</h4><ol>${li(f.mouvement)}</ol>
    <h4>Points d'attention</h4><ul class="attn">${li(f.attention)}</ul>
    <h4>Respiration</h4><p>${esc(f.respiration)}</p>
    ${f.apport ? `<h4>Intérêt pour tes objectifs</h4><p>${esc(f.apport)}</p>` : ""}
  </div>`;
}
function ficheResume(id) {
  const e = exo(id), hist = historyOf(id), b = bestOf(id);
  if (!hist.length) return `<p class="muted">Pas encore fait : les records et la courbe apparaîtront après ta première séance.</p>`;
  const pts = hasE1rm(e)
    ? hist.map(({ s, x }) => ({ y: Math.max(...workSets(x).map((z) => e1rm(z.kg, z.reps, e, s.pc))), label: dateShort(s.date) }))
    : hist.map(({ s, x }) => ({ y: Math.max(...workSets(x).map((z) => (isTemps(e) ? num(z.sec) : num(z.kg)))), label: dateShort(s.date) }));
  const titre = hasE1rm(e) ? "1RM estimé par séance" : isTemps(e) ? "Durée max par séance" : "Lest max par séance";
  const recs = recordsParReps(id);
  let h = objectifHtml(e);
  h += `<div class="bloc-f"><h4>${titre}</h4>${lineChart(pts, isTemps(e) ? "s" : "kg")}</div>`;
  h += `<div class="records">
    ${hasE1rm(e) ? `<div class="stat"><b>${b.e1rm ? fmt(b.e1rm, 1) : "—"}</b><span>1RM estimé (kg)${b.e1rmSet ? ` · ${esc(kgLabel(b.e1rmSet.kg, e))} × ${b.e1rmSet.reps}` : ""}</span></div>` : ""}
    <div class="stat"><b>${b.maxKgSet ? esc(kgLabel(b.maxKg, e)) : "—"}</b><span>charge max${b.maxKgSet ? ` · × ${esc(vLabel(vOf(b.maxKgSet, e), e))} le ${dateShort(b.maxKgSet.date)}` : ""}</span></div>
    <div class="stat"><b>${b.maxReps ? esc(vLabel(b.maxReps, e)) : "—"}</b><span>max sur une série</span></div>
    ${hasE1rm(e) ? `<div class="stat"><b>${b.volSeance ? fmt(b.volSeance, 0) : "—"}</b><span>meilleur volume (kg)</span></div>` : ""}</div>`;
  if (recs.length) h += `<div class="bloc-f"><h4>${isTemps(e) ? "Records par charge" : "Records par nombre de reps"}</h4><table class="data"><thead><tr><th>${isTemps(e) ? "Charge" : isInter(e) ? "Suspensions" : "Reps"}</th><th class="n">${isTemps(e) ? "Durée" : "Meilleure charge"}</th><th class="n">Date</th></tr></thead><tbody>${recs.map((q) => `<tr><td><b>${isTemps(e) ? esc(kgLabel(q.cle, e)) : q.cle}</b></td><td class="n">${isTemps(e) ? `${q.val} s` : esc(kgLabel(q.val, e))}${b.e1rmSet && q.rm && q.rm >= b.e1rm - 0.01 ? ' <span class="pr">Record</span>' : ""}</td><td class="n"><a href="#historique/${esc(q.id)}">${dateShort(q.date)}</a></td></tr>`).join("")}</tbody></table>${hasE1rm(e) ? '<p class="muted small">« Record » : la série qui donne le meilleur 1RM estimé.</p>' : ""}</div>`;
  return h;
}
function ficheHistorique(id) {
  const e = exo(id), hist = historyOf(id);
  if (!hist.length) return `<p class="muted">Pas encore fait.</p>`;
  return hist.slice().reverse().map(({ s, x }) => {
    const d = DIFF.find((z) => z.v === diffOf(x)); let n = 0;
    return `<div class="bloc-f"><div class="row"><a class="grow" href="#historique/${esc(s.id)}"><b>${esc(dateLong(s.date))}</b></a>${s.decharge ? '<span class="muted small">décharge</span>' : s.reprise ? '<span class="muted small">reprise</span>' : ""}${d ? `<span class="pill" style="background:${d.c}" title="Difficulté ${d.v}">${d.v}</span>` : ""}</div>
      <table class="data"><tbody>${x.series.map((z) => `<tr><td>${z.t === "E" ? "Échauff." : "Série " + ++n}</td><td class="n"><b>${esc(kgLabel(z.kg, e))}</b> × ${esc(vLabel(vOf(z, e), e))}</td><td class="n muted">${z.rir !== undefined ? `${z.rir >= 4 ? "4+" : z.rir} en réserve` : ""}</td></tr>`).join("")}</tbody></table>${x.note ? `<p class="muted small">${esc(x.note)}</p>` : ""}</div>`;
  }).join("");
}
const F_TABS = [["technique", "Technique", ficheTechnique], ["resume", "Résumé", ficheResume], ["historique", "Historique", ficheHistorique]];
/** Fiche en trois onglets. page : affichée dans Progrès (avec les réglages dessous), sinon dans une fenêtre pendant la séance. */
function ficheOnglets(id, page = false) {
  const t = F_TABS.find((x) => x[0] === UI.ficheTab) || F_TABS[0];
  return `<div class="onglets" data-fiche="${esc(id)}" data-page="${page ? 1 : 0}"><div class="tabs" role="tablist">${F_TABS.map(([k, n]) => `<button type="button" role="tab" data-act="f-tab" data-v="${k}" aria-selected="${k === t[0]}">${n}</button>`).join("")}</div><div class="tab-corps" role="tabpanel">${t[2](id)}</div></div>`;
}
async function ouvrirFiche(id) {
  await chargerFiches();
  UI.ficheTab = "technique";
  modal(exo(id).nom, ficheOnglets(id), [{ label: "Fermer", value: null }], "large");
}

// ============================================================ Modales
function modal(title, bodyHtml, actions, cls = "") {
  return new Promise((resolve) => {
    const root = $("#modal-root");
    root.innerHTML = `<div class="modal-bg"><div class="modal ${cls}" role="dialog" aria-modal="true" aria-labelledby="m-title"><h3 id="m-title">${esc(title)}</h3><div>${bodyHtml}</div><div class="acts">${actions.map((a, i) => `<button type="button" class="btn ${a.cls || ""}" data-m="${i}">${esc(a.label)}</button>`).join("")}</div></div></div>`;
    const close = (v) => { root.innerHTML = ""; resolve(v); };
    root.querySelectorAll("[data-m]").forEach((b) => b.addEventListener("click", () => close(actions[+b.dataset.m].value)));
    root.querySelector(".modal-bg").addEventListener("click", (ev) => { if (ev.target.classList.contains("modal-bg")) close(undefined); });
    root.querySelector(".acts .btn:last-child").focus({ preventScroll: true });
    root.querySelector(".modal").scrollTop = 0;
  });
}
function pickExercise(title, excludeIds = []) {
  const opts = DB.exercices.filter((e) => !excludeIds.includes(e.id)).sort((a, b) => a.nom.localeCompare(b.nom, "fr"));
  const body = `<div class="list">${opts.map((e) => `<button type="button" class="item" data-pick="${esc(e.id)}"><span class="grow" style="text-align:left">${esc(e.nom)}</span><span class="r">${esc(fourchette(e))}</span></button>`).join("") || '<p class="muted">Tous les exercices sont déjà là. Crée-en un dans Progrès.</p>'}</div>`;
  return new Promise((resolve) => {
    modal(title, body, [{ label: "Annuler", cls: "secondary", value: null }]).then(resolve);
    $("#modal-root").querySelectorAll("[data-pick]").forEach((b) => b.addEventListener("click", () => { $("#modal-root").innerHTML = ""; resolve(b.dataset.pick); }));
  });
}

// ============================================================ Vues
function header(title, sub = "", right = "") {
  $("#top").innerHTML = `<div class="top-inner"><h1>${esc(title)}${sub ? `<span class="sub">${sub}</span>` : ""}</h1>${right}<div class="sync" id="sync" aria-live="polite"></div></div>`;
  setSyncText(UI.syncText || (CFG.token ? "" : "Sur ce téléphone seulement"), UI.syncErr);
}

function viewAccueil() {
  header("Carnet de musculation");
  const all = sortedSeances();
  let h = "";
  if (!DRAFT) h += updateBanner();
  if (!CFG.token) h += `<div class="banner warn">Tes séances sont gardées sur ce téléphone. Pour les sauvegarder sur GitHub, ajoute ton jeton dans <a href="#reglages">Réglages</a>.</div>`;
  if (DRAFT) {
    const st = draftStats();
    h += `<a class="card link" href="#seance" style="border-color:var(--accent)"><div class="row"><div class="grow"><h3>Séance ${DRAFT.num} en cours</h3><div class="muted small">${esc(DRAFT.nomProgramme)} · commencée à ${new Date(DRAFT.debut).toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" })} · ${st.sets} séries faites</div></div><span class="btn">Reprendre</span></div></a>`;
  }
  h += bilanAccueil() + carteRecup();
  const pause = joursPause(), rep = !DRAFT && pause !== null && pause >= PAUSE_REPRISE;
  if (rep) h += `<div class="banner"><b>Reprise après ${pause} jours sans séance.</b> Les charges ci-dessous sont allégées d'environ 10 % par rapport à ta dernière perf, avec le même nombre de séries. « Commencer » lance une séance de reprise ; la progression normale repart ensuite.</div>`;
  h += `<h2>Programmes</h2>`;
  DB.programmes.forEach((p) => {
    const lastP = all.find((s) => s.programme === p.id);
    const stag = p.items.filter((it) => stagnation(it.exo)).map((it) => exo(it.exo).nom);
    if (stag.length && !DRAFT) h += `<div class="banner warn"><b>Décharge conseillée</b> pour ${esc(p.nom)} : pas de progrès sur les ${STAGNE_SEANCES} dernières séances où tu as fait : ${stag.map(esc).join(", ")}. Une séance plus légère (−10 %, une série de moins) aide à repartir.<div class="row" style="margin-top:8px"><button type="button" class="btn secondary" data-act="start-dl" data-id="${esc(p.id)}">Séance de décharge</button></div></div>`;
    h += `<div class="card"><a class="row link" href="#apercu/${esc(p.id)}"><div class="grow"><h3>${esc(p.nom)}</h3><div class="muted small">${p.items.length} exercices · ${lastP ? "dernière fois le " + dateLong(lastP.date) : "jamais fait"}</div></div><span class="muted" aria-hidden="true">›</span></a>
      <div class="thumbs">${p.items.map((it) => thumb(exo(it.exo), "sm", false)).join("")}</div>
      ${pretHtml(p)}
      ${progTable(p, rep ? "reprise" : false, true)}
      <div class="row"><button type="button" class="btn grow" data-act="${rep ? "start-rep" : "start"}" data-id="${esc(p.id)}" ${DRAFT ? "disabled" : ""}>Commencer</button><a class="btn secondary" href="#apercu/${esc(p.id)}">Détail</a><a class="btn secondary" href="#programme/${esc(p.id)}">Modifier</a></div></div>`;
  });
  h += `<button type="button" class="btn secondary" data-act="new-prog">Nouveau programme</button>`;
  return h;
}

/** Détail d'un programme : tableau comme dans le carnet Word (bloc, exercice, séries × reps, charge, enchaînement). */
function viewApercu(id) {
  const p = DB.programmes.find((x) => x.id === id);
  if (!p) { header("Programme introuvable"); return `<p><a href="#accueil">Retour</a></p>`; }
  const pause = joursPause();
  const m = UI.apercuMode && UI.apercuMode.id === id ? UI.apercuMode.m : pause !== null && pause >= PAUSE_REPRISE ? "reprise" : "";
  const dl = m === "reprise" ? "reprise" : m === "decharge";
  const lib = { "": "", decharge: " · décharge", reprise: " · reprise" };
  header(p.nom, `Séance ${nextNum()} · ${dateLong(todayISO())}${lib[m]}`);
  const btn = (v, t) => `<button type="button" data-act="ap-mode" data-id="${esc(p.id)}" data-v="${v}" aria-pressed="${m === v}">${t}</button>`;
  let h = `<div class="seg" role="group" aria-label="Type de séance">${btn("", "Normale")}${btn("reprise", "Reprise")}${btn("decharge", "Décharge")}</div>`;
  if (m === "reprise") h += `<p class="muted small">Après une pause${pause ? ` (${pause} jours depuis ta dernière séance)` : ""} : charges à environ −10 % de ta dernière perf, même nombre de séries, 2 à 3 reps en réserve. La progression normale reprend à la séance suivante.</p>`;
  else if (m === "decharge") h += `<p class="muted small">Séance plus légère pour relancer une progression qui stagne : −10 % et une série de moins.</p>`;
  h += pretHtml(p) + `<div class="card">${progTable(p, dl, false)}</div>`;
  const notes = p.items.map((it) => { const s = suggest(it.exo, it.series, { decharge: dl, depart: it.depart, recalage: it.recalage }); return s.last || s.depart ? `<li><b>${esc(it.bloc ? it.bloc + " · " : "")}${esc(exo(it.exo).nom)}</b>${s.stagne && !m ? ' <span class="pr">Stagnation</span>' : ""} — ${esc(s.consigne)}</li>` : ""; }).join("");
  if (notes) h += `<div class="card"><h3>Pourquoi ces charges</h3><ul class="notes">${notes}</ul></div>`;
  const act = m === "reprise" ? "start-rep" : m === "decharge" ? "start-dl" : "start";
  const txt = m === "reprise" ? "Commencer la reprise" : m === "decharge" ? "Commencer la décharge" : "Commencer la séance";
  h += `<div class="row"><a class="btn secondary" href="#programme/${esc(p.id)}">Modifier</a><button type="button" class="btn grow" data-act="${act}" data-id="${esc(p.id)}" ${DRAFT ? "disabled" : ""}>${DRAFT ? "Une séance est déjà en cours" : txt}</button></div>`;
  return h;
}
/** Charge écrite comme dans le carnet : « Poids du corps », « 2 × 12 kg » pour les haltères. */
function chargeTxt(kg, e) {
  const k = num(kg);
  if (isCorps(e)) return k === 0 ? "PdC" : k > 0 ? `PdC + ${fmt(k)} kg` : `PdC − ${fmt(-k)} kg`;
  if (k === 0) return "à choisir";
  return paire(e) ? `2 × ${fmt(k)} kg` : `${fmt(k)} kg`;
}
function seriesTxt(n, v, e) {
  const suf = /par c[oô]t[eé]/i.test(e.unite || "") ? " / côté" : /par jambe/i.test(e.unite || "") ? " / jambe" : "";
  return isTemps(e) ? `${n} × ${v} s` : isInter(e) ? `${n} × ${v} susp.` : `${n} × ${v}${suf}`;
}
/** Tableau du programme. compact : sans le repos et l'enchaînement sous chaque exercice (accueil). */
function progTable(p, dl, compact) {
  let rows = "";
  groupBlocs(p.items).forEach((g) => {
    g.items.forEach(({ it }, k) => {
      const e = exo(it.exo), s = suggest(it.exo, it.series, { decharge: dl, depart: it.depart, recalage: it.recalage });
      let ens = restLabel(e.repos);
      if (g.ss) ens += k < g.items.length - 1 ? `, puis ${g.items[k + 1].it.bloc}` : `, puis retour ${g.items[0].it.bloc}`;
      const sous = [isInter(e) ? `${num(e.travail) || 7} s / ${num(e.pause) || 3} s` : "", compact ? "" : `Repos ${ens}`].filter(Boolean).join(" · ");
      rows += `<tr class="${k === 0 ? "grp" : ""}"><td class="b${g.ss ? " ss " + ssColor(g.lettre) : ""}">${esc(it.bloc || "")}</td><td>${hasFiche(it.exo) ? `<button type="button" class="lien-fiche" data-act="fiche" data-exo="${esc(it.exo)}">${esc(e.nom)}</button>` : esc(e.nom)}${sous ? `<div class="muted small">${esc(sous)}</div>` : ""}</td><td class="n nw">${esc(seriesTxt(s.n, s.reps, e))}</td><td class="nw">${esc(chargeTxt(s.kg, e))}</td></tr>`;
    });
  });
  return `<div class="tbl-wrap"><table class="data prog${compact ? " compact" : ""}"><thead><tr><th>Bloc</th><th>Exercice</th><th class="n">Séries × reps</th><th>Charge</th></tr></thead><tbody>${rows}</tbody></table></div>`;
}
/** Regroupe les exercices d'un même bloc (A1, A2, A3…) en superset. */
function groupBlocs(items) {
  const out = [];
  items.forEach((it, i) => {
    const m = /^([A-Za-z])\d/.exec(it.bloc || ""), l = m ? m[1].toUpperCase() : null, last = out[out.length - 1];
    if (l && last && last.lettre === l) last.items.push({ it, i }); else out.push({ lettre: l, items: [{ it, i }] });
  });
  out.forEach((g) => { g.ss = !!g.lettre && g.items.length > 1; });
  return out;
}
/** Couleur du superset (classe CSS ssc0…ssc5) : une couleur par lettre A, B, C… */
const ssColor = (lettre) => "ssc" + (((lettre || "A").toUpperCase().charCodeAt(0) - 65) % 6 + 6) % 6;
/** Séance en cours : une carte par exercice, qui défile de gauche à droite, et une bande de vignettes pour aller directement à l'un d'eux. */
function viewSeance() {
  if (!DRAFT) { location.hash = "#accueil"; return ""; }
  const st = draftStats(), total = DRAFT.exercices.length;
  const prevues = DRAFT.exercices.reduce((t, x) => t + (x.saute ? 0 : x.series.length), 0);
  $("#top").innerHTML = `<div class="top-inner seance-top"><h1>${esc(DRAFT.nomProgramme.split(" : ")[0])}<span class="sub">Séance ${DRAFT.num}${DRAFT.decharge ? " · décharge" : DRAFT.reprise ? " · reprise" : ""}</span></h1><button type="button" class="btn" data-act="finish">Terminer</button><div class="sync" id="sync" aria-live="polite" hidden></div></div>
    <div class="top-inner seance-st"><span><i>Durée</i><b id="chrono">${dur((Date.now() - DRAFT.debut) / 1000)}</b></span><span><i>Volume</i><b>${fmt(st.vol, 0)} kg</b></span><span><i>Séries</i><b>${st.sets} / ${prevues}</b></span></div>
    <div class="bande" id="bande">${DRAFT.exercices.map((x, xi) => {
      const e = exo(x.exo), n = x.series.length, f = x.series.filter((z) => z.ok).length, l = /^([A-Za-z])\d/.exec(x.bloc || "");
      return `<button type="button" data-act="x-go" data-x="${xi}" class="${l ? ssColor(l[1]) : ""}${x.saute ? " saute" : n && f === n ? " fini" : ""}" aria-label="Aller à ${esc(e.nom)}, ${f} série${f > 1 ? "s" : ""} sur ${n}">${thumb(e, "sm", false)}<span>${esc(x.bloc || String(xi + 1))}</span><u style="width:${n ? (100 * f) / n : 0}%"></u></button>`;
    }).join("")}<button type="button" data-act="x-go" data-x="${total}" class="fin" aria-label="Aller à la fin de la séance"><span class="thumb sm">✓</span><span>Fin</span></button></div>`;
  let h = `<div class="cartes" id="cartes">`;
  groupBlocs(DRAFT.exercices.map((x) => ({ bloc: x.bloc, x }))).forEach((g) => {
    const ss = g.ss ? { cls: ssColor(g.lettre), txt: `${g.items.length === 3 ? "Tri-set" : g.items.length > 3 ? "Circuit" : "Superset"} ${g.lettre}` } : null;
    g.items.forEach(({ i }) => {
      const carte = exoCard(DRAFT.exercices[i], i, ss);
      h += `<div class="carte-ex">${ss ? `<div class="superset ${ss.cls}"><div class="ss-head">${esc(ss.txt)}<span>${g.items.map((o) => (o.i === i ? `<b>${esc(o.it.bloc)}</b>` : esc(o.it.bloc))).join(" → ")}, puis recommence</span></div>${carte}</div>` : carte}</div>`;
    });
  });
  h += `<div class="carte-ex"><div class="card deck-end"><h3>Fin de séance</h3><p class="muted small">${st.sets} série${st.sets > 1 ? "s" : ""} cochée${st.sets > 1 ? "s" : ""} sur ${prevues}.</p><button type="button" class="btn secondary" data-act="x-add">Ajouter un exercice</button>
    <label class="field" for="d-date"><span>Date de la séance</span><input type="date" id="d-date" data-bind="date" value="${esc(DRAFT.date)}"></label>
    <div class="row"><button type="button" class="btn secondary texte-danger" data-act="abandon">Abandonner</button><button type="button" class="btn grow" data-act="finish">Terminer la séance</button></div></div></div></div>`;
  return h;
}
function exoCard(x, xi, ss = null) {
  const e = exo(x.exo), k = vKey(e), s = suggest(x.exo, x.series.filter((z) => z.t !== "E").length, { decharge: draftMode(), depart: x.depart, recalage: x.recalage }), prev = prevSetsOf(x.exo);
  const dAuto = !x.difficulte ? diffOf(x) : null, fait = x.series.some((z) => z.ok), tout = x.series.length && x.series.every((z) => z.ok);
  const chrono = isTemps(e) || isInter(e), dNote = diffOf(x);
  const complete = tout && dNote, sansDiff = !x.saute && tout && !dNote;
  let h = `<section class="ex${ss ? " ss" : ""}${x.saute ? " skipped" : ""}${complete ? " complete" : ""}" aria-labelledby="x-${xi}">
    <div class="ex-head">${thumb(e, "md")}<div class="grow"><h3 id="x-${xi}"><button type="button" class="nom" data-act="fiche" data-exo="${esc(x.exo)}">${x.bloc ? `<span class="bloc">${esc(x.bloc)}</span> ` : ""}${esc(e.nom)}</button></h3>
    <div class="ex-meta">${fourchette(e)} · repos ${restLabel(e.repos)}${isInter(e) ? ` · ${num(e.travail) || 7} s / ${num(e.pause) || 3} s` : ""}${e.unite ? " · " + esc(e.unite) : ""}</div></div>
    <button type="button" class="plus" data-act="x-menu" data-x="${xi}" aria-label="Options de l'exercice">⋮</button></div>`;
  if (x.saute) return h + `<button type="button" class="btn secondary" data-act="x-skip" data-x="${xi}">Reprendre cet exercice</button></section>`;
  h += `<p class="cible"><b>${esc(seriesTxt(s.n, s.reps, e))} · ${esc(chargeTxt(s.kg, e))}</b> ${s.stagne && !DRAFT.decharge && !DRAFT.reprise ? '<span class="pr">Stagnation</span> ' : ""}<span class="muted">${esc(s.consigne)}</span></p>${epingleHtml(e)}${objectifHtml(e, true)}
    <input class="note" id="note-${xi}" data-bind="note" data-x="${xi}" placeholder="Ajouter une remarque (montage, sensation…)" value="${esc(x.note)}" aria-label="Remarque">
    <table class="sets${chrono ? " chrono" : ""}"><thead><tr><th scope="col">Série</th><th scope="col">Précédent</th><th scope="col">${isCorps(e) ? "± kg" : "kg"}</th><th scope="col">${isTemps(e) ? "Sec." : isInter(e) ? "Susp." : "Reps"}</th>${chrono ? "" : '<th scope="col"><abbr title="Reps en réserve">Rés.</abbr></th>'}<th scope="col"><span class="sr">Fait</span>${chrono ? "▶" : "✓"}</th></tr></thead><tbody>`;
  const ech = !fait && !x.series.some((z) => z.t === "E") && barreDe(e) ? echauffement(e, Math.max(0, ...x.series.map((z) => num(z.kg)))) : [];
  if (ech.length) h = h.replace('<table class="sets', `<div class="echauf"><div class="grow"><b>Échauffement conseillé</b>${ech.map((z) => `<span>${fmt(z.kg)} kg × ${z.reps}<small>${esc(z.txt)}</small></span>`).join("")}</div><button type="button" class="btn doux" data-act="x-warm" data-x="${xi}">Ajouter</button></div><table class="sets`);
  let wn = 0;
  x.series.forEach((z, si) => {
    const label = z.t === "E" ? "É" : String(++wn), p = serieAvant(prev, x.series, si), ouvert = UI.rirOpen === `${xi}-${si}`;
    h += `<tr class="${z.ok ? "ok" : ""}"><td><button type="button" class="set-n${z.t === "E" ? " warm" : ""}" data-act="s-type" data-x="${xi}" data-s="${si}" aria-label="Série ${label}, toucher pour passer en ${z.t === "E" ? "série de travail" : "échauffement"}">${label}</button></td>
      <td>${p ? `<button type="button" class="prev" data-act="s-prev" data-x="${xi}" data-s="${si}" aria-label="Reprendre la série précédente">${esc(kgLabel(p.kg, e).replace(" kg", ""))} × ${num(p[k])}${isTemps(e) ? " s" : ""}</button>` : '<span class="muted">—</span>'}</td>
      <td><input id="kg-${xi}-${si}" inputmode="decimal" data-bind="kg" data-x="${xi}" data-s="${si}" value="${esc(fmt(z.kg))}" aria-label="Charge série ${label}"></td>
      <td><input id="v-${xi}-${si}" inputmode="numeric" data-bind="${k}" data-x="${xi}" data-s="${si}" value="${esc(num(z[k]))}" aria-label="${isTemps(e) ? "Secondes" : isInter(e) ? "Suspensions" : "Reps"} série ${label}"></td>
      ${chrono ? "" : `<td>${z.ok && z.t !== "E" ? `<button type="button" class="res" data-act="s-rir-open" data-x="${xi}" data-s="${si}" aria-expanded="${ouvert}" aria-label="Reps en réserve série ${label} : ${z.rir === undefined ? "non notées" : z.rir >= 4 ? "4 ou plus" : z.rir}">${z.rir === undefined ? "?" : z.rir >= 4 ? "4+" : z.rir}</button>` : ""}</td>`}
      <td><button type="button" class="check${chrono && !z.ok ? " go" : ""}" data-act="s-ok" data-x="${xi}" data-s="${si}" aria-pressed="${!!z.ok}" aria-label="${chrono && !z.ok ? "Lancer le chrono de la série " : "Série faite "}${label}">${chrono && !z.ok ? "▶" : "✓"}</button></td></tr>`;
    if (ouvert && z.ok && z.t !== "E" && !chrono) {
      h += `<tr class="rir-row"><td colspan="6"><span class="small">Combien de reps encore possibles ?</span><div>${[0, 1, 2, 3, 4].map((r) => `<button type="button" class="rir" data-act="s-rir" data-x="${xi}" data-s="${si}" data-v="${r}" aria-pressed="${z.rir === r}" aria-label="${r === 4 ? "4 reps ou plus" : r + " rep"} en réserve">${r === 4 ? "4+" : r}</button>`).join("")}</div></td></tr>`;
    }
  });
  h += `</tbody></table>
    <div class="row serie-pm"><button type="button" class="btn doux grow" data-act="s-add" data-x="${xi}">+ Ajouter une série</button><button type="button" class="btn doux" data-act="s-del" data-x="${xi}" aria-label="Retirer la dernière série" ${x.series.length ? "" : "disabled"}>−</button></div>`;
  if (fait) h += `<div><div class="ex-meta" style="margin-bottom:6px">Difficulté ressentie${dAuto ? ` · déduite des reps en réserve : <b>${dAuto}</b>` : ""}</div><div class="diff">${DIFF.map((d) => `<button type="button" style="--d:${d.c}" data-act="x-diff" data-x="${xi}" data-v="${d.v}" aria-pressed="${x.difficulte === d.v}" class="${dAuto === d.v ? "auto" : ""}"><b>${d.v}</b><small>${d.t}</small></button>`).join("")}</div>
    ${sansDiff ? `<p class="warn" role="alert">Difficulté ressentie non notée : touche une note de 1 à 5${chrono ? "" : " ou les reps en réserve"}. Sans elle, la prochaine proposition supposera une difficulté de 3.</p>` : ""}</div>`;
  return h + `</section>`;
}

/** Calendrier du mois : un point de couleur par séance, une couleur par programme. */
function calendrier() {
  const off = UI.mois || 0, d0 = new Date(); d0.setHours(12, 0, 0, 0); d0.setDate(1); d0.setMonth(d0.getMonth() + off);
  const m = isoDay(d0).slice(0, 7), n = new Date(d0.getFullYear(), d0.getMonth() + 1, 0).getDate(), vide = (d0.getDay() + 6) % 7, auj = todayISO();
  const mois = DB.seances.filter((s) => (s.date || "").startsWith(m));
  const gr = DB.grimpe.filter((g) => (g.date || "").startsWith(m));
  const progs = [...new Set(mois.map((s) => s.programme || ""))];
  const coul = (id) => { const i = DB.programmes.findIndex((p) => p.id === id); return `var(--c${i < 0 ? 5 : i % 6})`; };
  let j = "";
  for (let i = 0; i < vide; i++) j += "<span></span>";
  for (let k = 1; k <= n; k++) {
    const iso = `${m}-${String(k).padStart(2, "0")}`, ss = mois.filter((s) => s.date === iso), cg = gr.some((g) => g.date === iso) ? " grimpe" : "";
    j += ss.length ? `<a class="jour fait${cg}${iso === auj ? " auj" : ""}" style="--p:${coul(ss[0].programme)}" href="#historique/${esc(ss[ss.length - 1].id)}" aria-label="${k} : ${ss.length > 1 ? ss.length + " séances" : "séance " + ss[0].num}">${k}</a>` : `<span class="jour${cg}${iso === auj ? " auj" : ""}">${k}</span>`;
  }
  return `<div class="card cal"><div class="row"><button type="button" class="mini" data-act="cal" data-v="-1" aria-label="Mois précédent">‹</button><h3 class="grow">${esc(d0.toLocaleDateString("fr-FR", { month: "long", year: "numeric" }))}<span class="muted small">${mois.length} séance${mois.length > 1 ? "s" : ""}</span></h3><button type="button" class="mini" data-act="cal" data-v="1" aria-label="Mois suivant" ${off >= 0 ? "disabled" : ""}>›</button></div>
    <div class="cal-g">${["L", "M", "M", "J", "V", "S", "D"].map((x) => `<b>${x}</b>`).join("")}${j}</div>
    ${progs.length || gr.length ? `<div class="legende">${gr.length ? '<span><i class="gr"></i>Escalade</span>' : ""}${progs.map((id) => { const p = DB.programmes.find((q) => q.id === id); return `<span><i style="background:${coul(id)}"></i>${esc(p ? p.nom.split(" : ")[0] : "Séance libre")}</span>`; }).join("")}</div>` : ""}
    ${gr.length ? `<div class="sorties">${gr.slice().reverse().map((g) => `<div class="row"><span class="grow small"><b>${esc(dateShort(g.date))}</b> ${esc(grimpeTxt(g))}</span><button type="button" class="mini" data-act="gr-del" data-id="${esc(g.id)}" aria-label="Supprimer la sortie du ${esc(dateShort(g.date))}">✕</button></div>`).join("")}</div>` : ""}</div>`;
}
function viewHistorique() {
  header("Historique");
  const all = sortedSeances();
  if (!all.length) return (DB.grimpe.length ? calendrier() : "") + `<p class="muted">Aucune séance enregistrée.</p>`;
  let h = calendrier() + `<div class="list">`, curMonth = "";
  all.forEach((s) => {
    const m = new Date((s.date || todayISO()) + "T12:00:00").toLocaleDateString("fr-FR", { month: "long", year: "numeric" });
    if (m !== curMonth) { curMonth = m; h += `<h2 class="mois">${esc(m)}</h2>`; }
    const p = DB.programmes.find((x) => x.id === s.programme);
    const nS = s.exercices.reduce((t, x) => t + workSets(x).length, 0);
    h += `<a class="item seance" href="#historique/${esc(s.id)}"><div class="grow"><b>${esc(p ? p.nom : "Séance libre")}</b><div class="muted small">Séance ${s.num} · ${esc(dateLong(s.date))}${s.decharge ? " · décharge" : s.reprise ? " · reprise" : ""}${META.modIds.includes(s.id) ? " · en attente d'envoi" : ""}</div>
      <div class="chiffres"><span><i>Durée</i>${s.duree ? dur(s.duree) : "—"}</span><span><i>Volume</i>${fmt(seanceVolume(s), 0)} kg</span><span><i>Séries</i>${nS}</span></div>
      <div class="thumbs">${s.exercices.map((x) => thumb(exo(x.exo), "xs", false)).join("")}</div></div></a>`;
  });
  return h + `</div>`;
}

/** Vue d'ensemble pour l'ordinateur : une ligne par exercice, une colonne par séance (meilleure série). */
function viewTableau() {
  header("Tableau du carnet", "vue d'ensemble pour l'ordinateur");
  const progs = DB.programmes.filter((p) => DB.seances.some((s) => s.programme === p.id));
  const filtre = UI.tabProg || "tous";
  const seances = sortedSeances().filter((s) => filtre === "tous" || s.programme === filtre);
  let h = `<div class="row wrap tab-filtres"><button type="button" class="mini${filtre === "tous" ? " on" : ""}" data-act="tab-prog" data-v="tous">Toutes les séances</button>${progs.map((p) => `<button type="button" class="mini${filtre === p.id ? " on" : ""}" data-act="tab-prog" data-v="${esc(p.id)}">${esc(p.nom)}</button>`).join("")}</div>`;
  if (!seances.length) return h + `<p class="muted">Aucune séance enregistrée.</p>`;
  // ordre des lignes : ordre des programmes, puis ordre d'apparition
  const ordre = [];
  const ajoute = (id) => { if (!ordre.includes(id)) ordre.push(id); };
  (filtre === "tous" ? DB.programmes : DB.programmes.filter((p) => p.id === filtre)).forEach((p) => (p.items || []).forEach((it) => { if (seances.some((s) => s.exercices.some((x) => x.exo === it.exo))) ajoute(it.exo); }));
  seances.slice().reverse().forEach((s) => s.exercices.forEach((x) => ajoute(x.exo)));
  h += `<div class="tbl-wrap tableau"><table class="data grille"><thead><tr><th class="col-exo">Exercice</th>${seances.map((s) => `<th><a href="#historique/${esc(s.id)}">S${s.num}</a><span>${esc(new Date((s.date || todayISO()) + "T12:00:00").toLocaleDateString("fr-FR", { day: "numeric", month: "short" }))}</span></th>`).join("")}</tr></thead><tbody>`;
  ordre.forEach((id) => {
    const e = exo(id);
    h += `<tr><th class="col-exo"><a href="#exercice/${esc(id)}">${esc(e.nom)}</a></th>`;
    seances.forEach((s) => {
      const x = s.exercices.find((y) => y.exo === id);
      if (!x || !workSets(x).length) { h += `<td class="vide">·</td>`; return; }
      const sets = workSets(x);
      const best = sets.reduce((b, z) => (setScore(z, e, s.pc) > setScore(b, e, s.pc) ? z : b), sets[0]);
      const d = DIFF.find((z) => z.v === diffOf(x));
      const detail = sets.map((z) => `${kgLabel(z.kg, e)} × ${vLabel(vOf(z, e), e)}`).join(" | ");
      h += `<td title="${esc(detail)}"><b>${esc(kgLabel(best.kg, e))}</b> × ${esc(vLabel(vOf(best, e), e))}<span class="muted"> · ${sets.length} sér.</span>${d ? `<i class="dot" style="background:${d.c}" title="Difficulté ${d.v}"></i>` : ""}</td>`;
    });
    h += `</tr>`;
  });
  h += `</tbody></table></div><p class="muted small">Chaque case montre la meilleure série de la séance ; survole-la pour voir toutes les séries. Clique sur une séance ou un exercice pour le détail.</p>`;
  return h;
}

function viewSeanceDetail(id) {
  const s = DB.seances.find((x) => x.id === id);
  if (!s) { header("Séance introuvable"); return `<p>Cette séance n'existe plus. <a href="#historique">Retour à l'historique</a></p>`; }
  header(`Séance ${s.num}`, esc(dateLong(s.date)) + (s.decharge ? " · décharge" : s.reprise ? " · reprise" : "") + (s.pc ? ` · ${fmt(s.pc, 1)} kg` : ""));
  const others = DB.seances.filter((x) => (x.date || "") < (s.date || "") || ((x.date || "") === (s.date || "") && x.num < s.num));
  let h = `<div class="stats"><div class="stat"><b>${s.duree ? dur(s.duree) : "—"}</b><span>durée</span></div><div class="stat"><b>${s.exercices.reduce((t, x) => t + workSets(x).length, 0)}</b><span>séries</span></div><div class="stat"><b>${fmt(seanceVolume(s), 0)}</b><span>kg soulevés</span></div></div>`;
  s.exercices.forEach((x) => {
    const e = exo(x.exo), d = DIFF.find((z) => z.v === diffOf(x));
    const before = bestOf(x.exo, others), now = bestOf(x.exo, [s]);
    const isPr = historyOf(x.exo, others).length && now.score > before.score + 0.01;
    let wn = 0;
    h += `<div class="card"><div class="row">${thumb(e, "sm")}${x.bloc ? `<span class="bloc">${esc(x.bloc)}</span>` : ""}<a class="grow" href="#exercice/${esc(x.exo)}"><h3>${esc(e.nom)}</h3></a>${isPr ? '<span class="pr">Record</span>' : ""}${d ? `<span class="pill" style="background:${d.c}" title="Difficulté ${d.v}">${d.v}</span>` : ""}</div>
      <div class="tbl-wrap"><table class="data"><tbody>${x.series.map((z) => `<tr><td>${z.t === "E" ? "Échauff." : "Série " + ++wn}</td><td class="n">${esc(kgLabel(z.kg, e))}</td><td class="n">× ${esc(vLabel(vOf(z, e), e))}</td><td class="n muted">${hasE1rm(e) ? `1RM ≈ ${fmt(e1rm(z.kg, z.reps, e, s.pc), 1)}` : ""}${z.rir !== undefined ? ` · RIR ${z.rir >= 4 ? "4+" : z.rir}` : ""}</td></tr>`).join("")}</tbody></table></div>
      ${x.note ? `<div class="muted small">${esc(x.note)}</div>` : ""}</div>`;
  });
  h += `<button type="button" class="btn danger" data-act="del-seance" data-id="${esc(s.id)}">Supprimer cette séance</button>`;
  return h;
}

const lundi = (d) => { const x = new Date(d); x.setHours(12, 0, 0, 0); x.setDate(x.getDate() - ((x.getDay() + 6) % 7)); return x; };
const isoDay = (d) => d.getFullYear() + "-" + String(d.getMonth() + 1).padStart(2, "0") + "-" + String(d.getDate()).padStart(2, "0");
/** Séries de travail par muscle sur une semaine (lundi → dimanche) : principal = 1, secondaire = 0,5. */
function volumeSemaine(offset) {
  const deb = lundi(new Date()); deb.setDate(deb.getDate() + 7 * offset);
  const fin = new Date(deb); fin.setDate(fin.getDate() + 6);
  const a = isoDay(deb), b = isoDay(fin), out = {};
  let nb = 0;
  DB.seances.filter((s) => s.date >= a && s.date <= b).forEach((s) => {
    nb++;
    s.exercices.forEach((x) => { const m = musclesOf(exo(x.exo)), n = workSets(x).length; m.p.forEach((z) => { out[z] = (out[z] || 0) + n; }); m.s.forEach((z) => { out[z] = (out[z] || 0) + n / 2; }); });
  });
  return { out, deb, fin, nb };
}
/** Famille d'un exercice, d'après son premier muscle principal : jambes, poussée, tirage ou tronc. Les avant-bras restent à part. */
const FAMILLES = {
  quadriceps: "jambes", ischios: "jambes", fessiers: "jambes", mollets: "jambes", pectoraux: "poussee", triceps: "poussee", "deltoides-ant": "poussee", dentele: "poussee",
  dorsaux: "tirage", trapezes: "tirage", "deltoides-post": "tirage", biceps: "tirage", abdos: "tronc", obliques: "tronc", lombaires: "tronc"
};
const familleOf = (e) => FAMILLES[musclesOf(e).p[0]] || "";
/** Chiffres de la semaine : séries, durée et répartition par famille. */
function bilanSemaine(offset) {
  const v = volumeSemaine(offset), a = isoDay(v.deb), b = isoDay(v.fin), ss = DB.seances.filter((s) => s.date >= a && s.date <= b);
  const f = { poussee: 0, tirage: 0, jambes: 0, tronc: 0 }; let series = 0, duree = 0, vol = 0;
  ss.forEach((s) => { duree += num(s.duree); vol += seanceVolume(s); s.exercices.forEach((x) => { const n = workSets(x).length, k = familleOf(exo(x.exo)); series += n; if (k) f[k] += n; }); });
  return { ...v, f, series, duree, volume: vol, jours: new Set(ss.map((s) => s.date)) };
}
function balance(t1, n1, t2, n2) {
  const t = n1 + n2;
  return `<div class="bal"><div class="bal-t"><span>${t1} <b>${n1}</b></span><span><b>${n2}</b> ${t2}</span></div><div class="bal-b" role="img" aria-label="${t1} ${n1} séries, ${t2} ${n2} séries"><i style="flex:${t ? n1 : 1}"></i><s style="flex:${t ? n2 : 1}"></s></div></div>`;
}
const equilibreHtml = (f) => balance("Poussée", f.poussee, "Tirage", f.tirage) + balance("Haut", f.poussee + f.tirage, "Jambes", f.jambes);
const semTxt = (sec) => { const m = Math.round(sec / 60); return m >= 60 ? `${Math.floor(m / 60)} h ${String(m % 60).padStart(2, "0")}` : `${m} min`; };
/** Bilan de la semaine en tête de l'accueil. */
function bilanAccueil() {
  const b = bilanSemaine(0), p = bilanSemaine(-1), auj = todayISO();
  const jours = ["L", "M", "M", "J", "V", "S", "D"].map((l, i) => { const d = new Date(b.deb); d.setDate(d.getDate() + i); const iso = isoDay(d); return `<span class="${b.jours.has(iso) ? "fait" : ""}${DB.grimpe.some((g) => g.date === iso) ? " grimpe" : ""}${iso === auj ? " auj" : ""}"><i>${l}</i><b>${d.getDate()}</b></span>`; }).join("");
  const ec = (y) => (p.nb ? `<small>Sem. passée : ${y}</small>` : "");
  return `<section class="card bilan" aria-label="Bilan de la semaine"><div class="row"><h2 class="grow">Ma semaine</h2><a class="mini" href="#exercices">Détail ›</a></div>
    <div class="sem">${jours}</div>
    <div class="trio"><div><b>${b.nb}</b><span>séance${b.nb > 1 ? "s" : ""}</span>${ec(p.nb)}</div><div><b>${b.series}</b><span>séries</span>${ec(p.series)}</div><div><b>${b.duree ? semTxt(b.duree) : "—"}</b><span>de musculation</span>${ec(p.duree ? semTxt(p.duree) : "—")}</div></div>
    ${b.series ? `<div class="bilan-b">${bodyMapHeat(b.out, "md")}<div class="grow">${equilibreHtml(b.f)}</div></div>` : '<p class="muted small">Pas encore de séance cette semaine.</p>'}</section>`;
}
// ============================================================ Récupération par muscle
/** Équivalent en séries difficiles d'une heure d'escalade à effort moyen. « brachial » représente ici les avant-bras. */
const GRIMPE = {
  bloc: { nom: "Bloc", ch: { brachial: 6, dorsaux: 4, biceps: 3.5, trapezes: 2, "deltoides-post": 2, abdos: 2, triceps: 1 } },
  voie: { nom: "Voie", ch: { brachial: 6, dorsaux: 3, biceps: 2.5, trapezes: 1.5, "deltoides-post": 1, abdos: 1, mollets: 1 } },
  poutre: { nom: "Poutre", ch: { brachial: 8, dorsaux: 2, biceps: 1, trapezes: 1 } }
};
const EFFORT = [[1, "Facile"], [2, "Modéré"], [3, "Moyen"], [4, "Dur"], [5, "Max"]];
const grimpeTxt = (g) => `${(GRIMPE[g.type] || GRIMPE.bloc).nom}, ${semTxt(num(g.duree) * 60)}, effort ${(EFFORT.find((x) => x[0] === g.effort) || EFFORT[2])[1].toLowerCase()}`;
const nomRecup = (k) => (k === "brachial" ? "Avant-bras" : ZONES[k][2]);
/** Heures écoulées depuis la fin d'un effort (fin de journée si l'heure n'est pas connue). */
const heuresDepuis = (iso, date) => Math.max(0, (Date.now() - (iso ? new Date(iso).getTime() : new Date(date + "T19:00:00").getTime())) / 36e5);
/**
 * Récupération estimée de chaque muscle, de 0 à 100 %. Chaque effort fatigue le muscle selon le nombre de séries
 * (principal = 1, secondaire = ½) et la difficulté, puis la fatigue s'efface en 30 à 78 h. Les efforts s'additionnent.
 */
function recuperation() {
  const f = {}, fin = {};
  const effort = (k, S, h) => {
    if (!ZONES[k] || S <= 0) return;
    const F = 1 - Math.exp(-S / 5), T = 30 + 48 * F;
    if (h >= T) return;
    f[k] = (f[k] || 0) + F * (1 - h / T); fin[k] = Math.max(fin[k] || 0, T - h);
  };
  const limite = isoDay(new Date(Date.now() - 5 * 864e5));
  DB.seances.filter((s) => (s.date || "") >= limite).forEach((s) => {
    const memeJour = s.debut && isoDay(new Date(s.debut)) === s.date, h = heuresDepuis(memeJour ? new Date(new Date(s.debut).getTime() + num(s.duree) * 1000).toISOString() : "", s.date), S = {};
    s.exercices.forEach((x) => { const m = musclesOf(exo(x.exo)), n = workSets(x).length * [0.8, 0.8, 0.9, 1, 1.15, 1.3][diffOf(x) || 3]; m.p.forEach((k) => { S[k] = (S[k] || 0) + n; }); m.s.forEach((k) => { S[k] = (S[k] || 0) + n / 2; }); });
    Object.entries(S).forEach(([k, n]) => effort(k, n, h));
  });
  DB.grimpe.filter((g) => (g.date || "") >= limite).forEach((g) => {
    const h = heuresDepuis(g.fin, g.date), q = Math.min(3, num(g.duree) / 60) * [1, 0.5, 0.75, 1, 1.25, 1.5][g.effort || 3];
    Object.entries((GRIMPE[g.type] || GRIMPE.bloc).ch).forEach(([k, n]) => effort(k, n * q, h));
  });
  const out = {};
  Object.keys(ZONES).forEach((k) => { out[k] = { pc: Math.round(100 * (1 - Math.min(1, f[k] || 0))), h: fin[k] || 0 }; });
  return out;
}
const SEUIL_PRET = 80;
/** « ce soir », « demain matin »… pour la fin de la récupération. */
function quandTxt(h) {
  const d = new Date(Date.now() + h * 36e5), j = Math.round((new Date(isoDay(d) + "T12:00:00") - new Date(todayISO() + "T12:00:00")) / 864e5), m = d.getHours() < 12 ? "matin" : d.getHours() < 18 ? "après-midi" : "soir";
  return j === 0 ? (m === "matin" ? "ce matin" : m === "soir" ? "ce soir" : "cet après-midi") : (j === 1 ? "demain " : d.toLocaleDateString("fr-FR", { weekday: "long" }) + " ") + m;
}
function carteRecup() {
  const r = recuperation(), l = Object.entries(r).filter(([, x]) => x.pc < 97).sort((a, b) => a[1].pc - b[1].pc);
  const der = DB.grimpe[DB.grimpe.length - 1], side = (sd) => `<span class="body"><img src="img/muscles/${sd === "f" ? "front" : "back"}.webp" alt="">${l.filter(([k]) => ZONES[k][1] === sd).map(([k, x]) => `<img src="img/muscles/main/muscle-${ZONES[k][0]}.svg" alt="" style="opacity:${Math.min(1, 0.15 + (100 - x.pc) / 75).toFixed(2)}">`).join("")}</span>`;
  const cls = (p) => (p >= SEUIL_PRET ? "bon" : p >= 50 ? "moyen" : "bas");
  return `<section class="card recup" aria-label="Récupération"><div class="row"><h2 class="grow">Récupération</h2><button type="button" class="btn doux" data-act="grimpe">J'ai grimpé</button></div>
    ${l.length ? `<div class="bilan-b"><span class="bodymap md" role="img" aria-label="Muscles encore fatigués, en rouge">${side("f")}${side("b")}</span><ul class="grow">${l.slice(0, 5).map(([k, x]) => `<li class="${cls(x.pc)}"><span>${esc(nomRecup(k))}</span><b>${x.pc} %</b><i><s style="width:${x.pc}%"></s></i></li>`).join("")}</ul></div>
    <p class="muted small">${l.length > 5 ? `Les autres muscles sont à ${l[5][1].pc} % ou plus. ` : ""}Tout sera récupéré ${esc(quandTxt(Math.max(...l.map((x) => x[1].h))))}. Estimation d'après tes séries, leur difficulté et tes sorties d'escalade : tes sensations priment.</p>` : `<p class="muted small">Tous les muscles sont récupérés.</p>`}
    ${der ? `<p class="muted small">Dernière sortie : ${esc(grimpeTxt(der))} (${esc(dateLong(der.date))}).</p>` : `<p class="muted small">Note tes sorties d'escalade ici : elles comptent surtout pour les avant-bras, les dorsaux et les biceps.</p>`}</section>`;
}
/** État des muscles principaux d'un programme avant de le commencer. */
function pretHtml(p) {
  const r = recuperation(), ks = [...new Set(p.items.flatMap((it) => musclesOf(exo(it.exo)).p))].filter((k) => r[k] && r[k].pc < SEUIL_PRET).sort((a, b) => r[a].pc - r[b].pc);
  return ks.length ? `<p class="pret moyen">Encore en récupération : ${ks.slice(0, 3).map((k) => `${esc(nomRecup(k).toLowerCase())} ${r[k].pc} %`).join(", ")}${ks.length > 3 ? ` et ${ks.length - 3} autre${ks.length > 4 ? "s" : ""}` : ""}</p>` : '<p class="pret bon">Muscles du programme récupérés</p>';
}
/** Petit formulaire « J'ai grimpé » : type, durée, effort, date. */
async function noterGrimpe() {
  const d = DB.grimpe[DB.grimpe.length - 1] || {};
  UI.gr = { type: d.type || "bloc", duree: d.duree || 90, effort: 3 };
  let date = todayISO();
  const seg = (k, l, t) => `<div class="field"><span>${t}</span><div class="seg" role="group" aria-label="${t}">${l.map(([v, n]) => `<button type="button" data-act="gr-v" data-k="${k}" data-v="${v}" aria-pressed="${UI.gr[k] === v}">${n}</button>`).join("")}</div></div>`;
  const m = modal("J'ai grimpé", `<div class="grimpe">${seg("type", Object.entries(GRIMPE).map(([k, g]) => [k, g.nom]), "Type")}${seg("duree", [[30, "30 min"], [60, "1 h"], [90, "1 h 30"], [120, "2 h"], [180, "3 h"]], "Temps passé à grimper, repos compris")}${seg("effort", EFFORT, "Effort ressenti")}<label class="field" for="gr-d"><span>Date</span><input type="date" id="gr-d" value="${date}" max="${date}"></label></div>`, [{ label: "Annuler", cls: "secondary", value: false }, { label: "Enregistrer", value: true }]);
  $("#gr-d").addEventListener("input", (ev) => { date = ev.target.value; });
  if ((await m) !== true) return;
  if (!date || date > todayISO()) date = todayISO();
  const g = { id: uid(), date, ...UI.gr }; if (date === todayISO()) g.fin = new Date().toISOString();
  DB.grimpe = DB.grimpe.concat([g]).sort((a, b) => a.date.localeCompare(b.date)); META.grMod.push(g.id); saveDB(); scheduleSync();
  toast("Sortie d'escalade enregistrée."); render();
}
/** Carte du corps colorée selon le nombre de séries de la semaine. */
function bodyMapHeat(vol, size = "lg") {
  const max = Math.max(8, ...Object.values(vol));
  const side = (sd) => `<span class="body"><img src="img/muscles/${sd === "f" ? "front" : "back"}.webp" alt="">${Object.entries(vol).filter(([k]) => ZONES[k] && ZONES[k][1] === sd).map(([k, v]) => `<img src="img/muscles/main/muscle-${ZONES[k][0]}.svg" alt="" style="opacity:${(0.25 + 0.75 * Math.min(1, v / max)).toFixed(2)}">`).join("")}</span>`;
  return `<span class="bodymap ${size}" role="img" aria-label="Volume de la semaine par muscle">${side("f")}${side("b")}</span>`;
}
function viewExercices() {
  header("Progrès");
  const off = UI.semaine || 0, v = bilanSemaine(off);
  const weeks = [-3, -2, -1, 0].map((k) => volumeSemaine(off + k).out);
  const rows = Object.keys(ZONES).map((k) => [k, v.out[k] || 0]).filter(([k]) => weeks.some((w) => w[k])).sort((a, b) => b[1] - a[1]);
  const maxV = Math.max(10, ...rows.map((r) => r[1]));
  const fmtD = (d) => d.toLocaleDateString("fr-FR", { day: "numeric", month: "short" });
  let h = `<div class="card"><div class="row"><button type="button" class="mini" data-act="sem" data-v="-1" aria-label="Semaine précédente">‹</button><h3 class="grow" style="text-align:center">${off === 0 ? "Cette semaine" : off === -1 ? "Semaine dernière" : "Semaine du " + fmtD(v.deb)}<span class="muted small" style="display:block;font-weight:400">${fmtD(v.deb)} – ${fmtD(v.fin)} · ${v.nb} séance${v.nb > 1 ? "s" : ""}</span></h3><button type="button" class="mini" data-act="sem" data-v="1" aria-label="Semaine suivante" ${off >= 0 ? "disabled" : ""}>›</button></div>
    ${v.series ? `<div class="trio"><div><b>${v.series}</b><span>séries</span></div><div><b>${v.duree ? semTxt(v.duree) : "—"}</b><span>durée</span></div><div><b>${fmt(v.volume, 0)}</b><span>kg soulevés</span></div></div>` : ""}
    <div class="map-modal">${bodyMapHeat(v.out)}</div>
    ${v.series ? `<div>${equilibreHtml(v.f)}</div>` : ""}
    ${rows.length ? `<div class="tbl-wrap"><table class="data vol"><thead><tr><th>Muscle</th><th class="n">S-3</th><th class="n">S-2</th><th class="n">S-1</th><th class="n">Séries</th></tr></thead><tbody>${rows.map(([k, n]) => `<tr><td>${esc(ZONES[k][2])}<div class="vbar"><i style="width:${(100 * n / maxV).toFixed(0)}%"></i></div></td>${weeks.slice(0, 3).map((w) => `<td class="n muted">${w[k] ? fmt(w[k], 1) : "·"}</td>`).join("")}<td class="n"><b>${fmt(n, 1)}</b></td></tr>`).join("")}</tbody></table></div>` : '<p class="muted small">Aucune séance cette semaine.</p>'}
    <p class="muted small">Séries de travail : muscle principal = 1, secondaire = ½. Dans l'équilibre, chaque exercice compte une seule fois, selon son muscle principal (les avant-bras n'y comptent pas). L'escalade n'est pas comptée ici, seulement dans la récupération de l'accueil.</p></div>`;
  const pts = POIDS.list.slice(-30).map(([d, k]) => ({ y: k, label: dateShort(d) }));
  h += `<div class="card"><h3>Poids de corps</h3><p class="small">Valeur utilisée : <b>${fmt(poidsActuel(), 1)} kg</b>${CFG.poidsAuto && POIDS.list.length ? ` (moyenne 7 j, carnet nutrition, dernière pesée ${dateShort(POIDS.list[POIDS.list.length - 1][0])})` : " (saisie dans Réglages)"}</p>${pts.length > 1 ? lineChart(pts, "kg") : ""}${POIDS.err ? `<div class="banner warn">${esc(POIDS.err)}</div>` : ""}</div>`;
  const used = DB.exercices.slice().sort((a, b) => a.nom.localeCompare(b.nom, "fr"));
  h += `<h2>Exercices</h2><p class="muted small">1RM estimé = charge que tu pourrais soulever une fois (formule d'Epley). Pour les exercices au poids du corps, ton poids est ajouté.</p><div class="list">`;
  used.forEach((e) => {
    const hist = historyOf(e.id), b = bestOf(e.id);
    const last = hist.length ? hist[hist.length - 1] : null;
    const lastTop = last ? workSets(last.x).reduce((m, z) => (num(z.kg) > num(m.kg) ? z : m), workSets(last.x)[0]) : null;
    h += `<a class="item" href="#exercice/${esc(e.id)}">${thumb(e, "sm", false)}<div class="grow"><b>${esc(e.nom)}</b>${stagnation(e.id) ? ' <span class="pr">Stagnation</span>' : ""}<div class="muted small">${last ? `Dernière fois : ${esc(kgLabel(lastTop.kg, e))} × ${esc(vLabel(vOf(lastTop, e), e))} (${dateShort(last.s.date)})` : "Pas encore fait"}</div></div><div class="r">${hasE1rm(e) && b.e1rm ? `1RM ≈ ${fmt(b.e1rm, 0)} kg` : b.maxReps ? `max ${esc(vLabel(b.maxReps, e))}` : ""}<br>${hist.length} séance${hist.length > 1 ? "s" : ""}</div></a>`;
  });
  h += `</div><button type="button" class="btn secondary" data-act="new-exo">Nouvel exercice</button>`;
  return h;
}

function lineChart(points, unit) {
  if (points.length < 2) return `<p class="muted small">Le graphique apparaît à partir de deux séances.</p>`;
  const W = 360, H = 190, L = 34, R = 8, Tp = 18, B = 22;
  const ys = points.map((p) => p.y), min = Math.min(...ys), max = Math.max(...ys);
  const pad = (max - min) * 0.15 || Math.max(1, max * 0.05), y0 = min - pad, y1 = max + pad;
  const X = (i) => L + (i * (W - L - R)) / (points.length - 1), Y = (v) => Tp + (1 - (v - y0) / (y1 - y0)) * (H - Tp - B);
  const ticks = [y0 + (y1 - y0) * 0.1, (y0 + y1) / 2, y1 - (y1 - y0) * 0.1];
  const path = points.map((p, i) => `${i ? "L" : "M"}${X(i).toFixed(1)},${Y(p.y).toFixed(1)}`).join(" ");
  const area = `${path} L${X(points.length - 1).toFixed(1)},${H - B} L${L},${H - B} Z`;
  const step = Math.ceil(points.length / 6);
  return `<svg class="chart" viewBox="0 0 ${W} ${H}" role="img" aria-label="Évolution ${esc(unit)}">
    ${ticks.map((t) => `<line x1="${L}" x2="${W - R}" y1="${Y(t)}" y2="${Y(t)}" stroke="var(--line)" stroke-width="1"/><text x="${L - 6}" y="${Y(t) + 4}" text-anchor="end" font-size="11" fill="var(--muted)">${fmt(t, 0)}</text>`).join("")}
    <path d="${area}" fill="var(--accent)" opacity=".12"/><path d="${path}" fill="none" stroke="var(--accent)" stroke-width="2.5" stroke-linejoin="round"/>
    ${points.map((p, i) => `<circle cx="${X(i)}" cy="${Y(p.y)}" r="${i === points.length - 1 ? 5 : 3}" fill="var(--accent)"/>`).join("")}
    ${points.map((p, i) => ((i % step === 0 && points.length - 1 - i >= step / 2) || i === points.length - 1) ? `<text x="${X(i)}" y="${H - 8}" text-anchor="${i === points.length - 1 ? "end" : "middle"}" font-size="11" fill="var(--muted)">${esc(p.label)}</text>` : "").join("")}
    <text x="${X(points.length - 1) - 6}" y="${Y(points[points.length - 1].y) - 9}" text-anchor="end" font-size="12" font-weight="600" fill="var(--ink)">${fmt(points[points.length - 1].y, 1)} ${esc(unit)}</text>
  </svg>`;
}

function viewExercice(id) {
  const e = DB.exercices.find((x) => x.id === id);
  if (!e) { header("Exercice introuvable"); return `<p><a href="#exercices">Retour</a></p>`; }
  header(e.nom, esc(e.unite || ""));
  let h = ficheOnglets(id, true);
  h += e.epingle ? epingleHtml(e) : `<button type="button" class="btn secondary" data-act="epingle" data-exo="${esc(e.id)}">Épingler une note</button>`;
  const ob = e.objectif || {};
  h += `<details class="card"><summary><h3>Objectif</h3></summary>${ob.date ? "" : '<p class="muted small">Pas d\'objectif : fixe une charge, des reps et une date à atteindre.</p>'}
    <div class="fgrid">
      <label class="field" for="o-kg"><span>${isCorps(e) ? "Lest (kg)" : "Charge (kg)"}</span><input id="o-kg" inputmode="decimal" value="${ob.kg !== undefined ? esc(fmt(ob.kg)) : ""}"></label>
      <label class="field" for="o-reps"><span>${isTemps(e) ? "Secondes" : isInter(e) ? "Suspensions" : "Reps"}</span><input id="o-reps" inputmode="numeric" value="${ob.reps !== undefined ? esc(ob.reps) : ""}"></label>
      <label class="field wide" for="o-date"><span>Date</span><input type="date" id="o-date" value="${esc(ob.date || "")}"></label>
    </div>
    <p class="muted small">Le pourcentage compare ta dernière séance au départ et à la cible (1RM estimé). Le trait sur la barre montre où tu devrais être aujourd'hui pour arriver à l'heure. Vide les champs pour supprimer l'objectif.</p>
    <button type="button" class="btn" data-act="save-obj" data-id="${esc(e.id)}">Enregistrer l'objectif</button></details>`;
  h += `<details class="card"><summary><h3>Réglages de l'exercice</h3></summary>
    <div class="fgrid">
      <label class="field wide" for="e-nom"><span>Nom</span><input id="e-nom" value="${esc(e.nom)}"></label>
      <label class="field wide" for="e-mode"><span>Type d'exercice</span><select id="e-mode">${[["charge", "Charge (kg) et reps"], ["corps", "Poids du corps ± lest, reps"], ["temps", "Au temps (gainage, planche…)"], ["intervalles", "Intervalles (poutre, repeaters…)"]].map(([v, t]) => `<option value="${v}"${(e.mode || "charge") === v ? " selected" : ""}>${t}</option>`).join("")}</select></label>
      <label class="field" for="e-min"><span>${isTemps(e) ? "Durée min (s)" : isInter(e) ? "Suspensions min" : "Reps min"}</span><input id="e-min" inputmode="numeric" value="${e.min}"></label>
      <label class="field" for="e-max"><span>${isTemps(e) ? "Durée max (s)" : isInter(e) ? "Suspensions max" : "Reps max"}</span><input id="e-max" inputmode="numeric" value="${e.max}"></label>
      ${isInter(e) ? `<label class="field" for="e-trav"><span>Suspension (s)</span><input id="e-trav" inputmode="numeric" value="${num(e.travail) || 7}"></label><label class="field" for="e-pause"><span>Pause (s)</span><input id="e-pause" inputmode="numeric" value="${num(e.pause) || 3}"></label>` : ""}
      <label class="field" for="e-incr"><span>Palier (kg)</span><input id="e-incr" inputmode="decimal" value="${fmt(e.incr)}"></label>
      <label class="field" for="e-repos"><span>Repos (s)</span><input id="e-repos" inputmode="numeric" value="${e.repos}"></label>
      <label class="field wide" for="e-unite"><span>Précision</span><input id="e-unite" value="${esc(e.unite || "")}" placeholder="Par haltère, reps par jambe…"></label>
      <label class="field wide check" for="e-paire"><input type="checkbox" id="e-paire"${e.paire ? " checked" : ""}> <span>Deux haltères : je note le poids d'un haltère, le volume compte les deux</span></label>
      <div class="field wide"><span>Muscles travaillés (toucher : principal → secondaire → aucun)</span><div class="chips">${Object.entries(ZONES).map(([k, z]) => { const m = musclesOf(e), st = m.p.includes(k) ? "p" : m.s.includes(k) ? "s" : ""; return `<button type="button" class="chip ${st}" data-act="mz" data-id="${esc(e.id)}" data-k="${k}" aria-pressed="${!!st}">${esc(z[2])}${st === "p" ? " · principal" : st === "s" ? " · secondaire" : ""}</button>`; }).join("")}</div></div>
    </div><button type="button" class="btn" data-act="save-exo" data-id="${esc(e.id)}">Enregistrer</button></details>`;
  return h;
}

function viewProgramme(id) {
  if (!UI.progEdit || UI.progEdit.id !== id) {
    const p = DB.programmes.find((x) => x.id === id);
    if (!p) { header("Programme introuvable"); return `<p><a href="#accueil">Retour</a></p>`; }
    UI.progEdit = JSON.parse(JSON.stringify(p));
  }
  const p = UI.progEdit;
  header("Modifier le programme", esc(p.nom));
  let h = `<label class="field" for="p-nom"><span>Nom du programme</span><input id="p-nom" data-pbind="nom" value="${esc(p.nom)}"></label>
    <p class="muted small">Le bloc sert à enchaîner les exercices : A1 → A2 → A3, puis retour à A1. Le minuteur t'indique l'exercice suivant.</p><div class="list">`;
  p.items.forEach((it, i) => {
    h += `<div class="card"><div class="row"><b class="grow">${esc(exo(it.exo).nom)}</b>
      <button type="button" class="mini" data-act="p-up" data-i="${i}" aria-label="Monter" ${i ? "" : "disabled"}>↑</button><button type="button" class="mini" data-act="p-down" data-i="${i}" aria-label="Descendre" ${i < p.items.length - 1 ? "" : "disabled"}>↓</button><button type="button" class="mini" data-act="p-del" data-i="${i}" aria-label="Retirer">✕</button></div>
      <div class="fgrid"><label class="field" for="p-bloc-${i}"><span>Bloc</span><input id="p-bloc-${i}" data-pbind="bloc" data-i="${i}" value="${esc(it.bloc)}"></label><label class="field" for="p-ser-${i}"><span>Séries</span><input id="p-ser-${i}" inputmode="numeric" data-pbind="series" data-i="${i}" value="${it.series}"></label></div></div>`;
  });
  h += `</div><button type="button" class="btn secondary" data-act="p-add">Ajouter un exercice</button>
    <div class="row"><button type="button" class="btn danger" data-act="p-remove">Supprimer</button><a class="btn secondary" href="#accueil" data-act="p-cancel">Annuler</a><button type="button" class="btn grow" data-act="p-save">Enregistrer</button></div>`;
  return h;
}

function plateHtml(target, barre) {
  const per = (num(target) - num(barre)) / 2;
  if (per < 0) return `<p class="muted">La barre seule pèse déjà ${fmt(barre)} kg.</p>`;
  const disques = CFG.disques.map(num).filter((d) => d > 0).sort((a, b) => b - a);
  let rest = per; const used = [];
  disques.forEach((d) => { while (rest >= d - 1e-9) { used.push(d); rest = Math.round((rest - d) * 1000) / 1000; } });
  return `<p>De chaque côté (${fmt(per)} kg) :</p><div class="plates">${used.map((d) => `<span class="plate">${fmt(d)}</span>`).join("") || '<span class="muted">aucun disque</span>'}</div>${rest > 0.001 ? `<p class="muted small">Il manque ${fmt(rest)} kg par côté avec tes disques : ${fmt(num(target) - rest * 2)} kg au plus proche.</p>` : ""}`;
}
function viewOutils() {
  header("Outils");
  const target = UI.plateTarget ?? 52, bi = UI.plateBar ?? 0, barre = CFG.barres[bi] || CFG.barres[0] || { poids: 20 };
  const rmKg = UI.rmKg ?? 48, rmReps = UI.rmReps ?? 10;
  return `<div class="card"><h3>Calculateur de disques</h3>
    <div class="fgrid"><label class="field" for="pl-t"><span>Charge totale (kg)</span><input id="pl-t" inputmode="decimal" data-tool="plateTarget" value="${esc(fmt(target))}"></label>
    <label class="field" for="pl-b"><span>Barre</span><select id="pl-b" data-tool="plateBar">${CFG.barres.map((b, i) => `<option value="${i}"${i === bi ? " selected" : ""}>${esc(b.nom)} (${fmt(b.poids)} kg)</option>`).join("")}</select></label></div>
    <div id="plate-out">${plateHtml(target, barre.poids)}</div><p class="muted small">Barres et disques disponibles : dans Réglages.</p></div>
    <div class="card"><h3>1RM estimé et pourcentages</h3>
    <div class="fgrid"><label class="field" for="rm-kg"><span>Charge (kg)</span><input id="rm-kg" inputmode="decimal" data-tool="rmKg" value="${esc(fmt(rmKg))}"></label><label class="field" for="rm-r"><span>Reps</span><input id="rm-r" inputmode="numeric" data-tool="rmReps" value="${esc(rmReps)}"></label></div>
    <div id="rm-out">${rmHtml(rmKg, rmReps)}</div></div>`;
}
function rmHtml(kg, reps) {
  const rm = num(kg) * (1 + num(reps) / 30);
  return `<p><b>1RM ≈ ${fmt(rm, 1)} kg</b></p><div class="tbl-wrap"><table class="data"><tbody>${[95, 90, 85, 80, 75, 70, 65, 60].map((p) => `<tr><td>${p} %</td><td class="n">${fmt(rm * p / 100, 1)} kg</td><td class="n muted">≈ ${Math.max(1, Math.round(30 * (100 / p - 1)))} reps</td></tr>`).join("")}</tbody></table></div>`;
}

function viewReglages() {
  header("Réglages");
  const last = META.lastSync ? new Date(META.lastSync).toLocaleString("fr-FR") : "jamais";
  const th = (v, t) => `<button type="button" data-act="theme" data-v="${v}" aria-pressed="${CFG.theme === v}">${t}</button>`;
  return `<div class="card"><h3>Apparence</h3><div class="seg" role="group" aria-label="Thème">${th("sombre", "Sombre")}${th("clair", "Clair")}${th("auto", "Comme le téléphone")}</div></div>` + updateCard() + `<div class="card"><h3>Sauvegarde GitHub</h3>
    <p class="muted small">Les séances sont enregistrées dans <code>seances.json</code> et les programmes dans <code>programmes.json</code> du dépôt privé, les sorties d'escalade dans <code>escalade.json</code>. Le jeton reste sur ce téléphone.</p>
    <div class="fgrid"><label class="field" for="g-owner"><span>Compte</span><input id="g-owner" data-cfg="owner" value="${esc(CFG.owner)}" autocapitalize="off"></label>
    <label class="field" for="g-repo"><span>Dépôt</span><input id="g-repo" data-cfg="repo" value="${esc(CFG.repo)}" autocapitalize="off"></label>
    <label class="field" for="g-branch"><span>Branche</span><input id="g-branch" data-cfg="branch" value="${esc(CFG.branch)}" autocapitalize="off"></label>
    <label class="field wide" for="g-token"><span>Jeton (fine-grained, Contents : lecture et écriture)</span><input id="g-token" type="password" data-cfg="token" value="${esc(CFG.token)}" autocomplete="off" placeholder="github_pat_…"></label></div>
    <div class="row wrap"><button type="button" class="btn" data-act="gh-test">Tester et synchroniser</button><span class="muted small">Dernière synchro : ${esc(last)}${pendingCount() ? ` · ${pendingCount()} modification(s) en attente` : ""}</span></div>
    ${META.lastError ? `<div class="banner warn">${esc(META.lastError)}</div>` : ""}</div>
    <div class="card"><h3>Poids de corps</h3>
    <p class="small">Utilisé pour les tractions, dips et suspensions : <b>${fmt(poidsActuel(), 1)} kg</b>${CFG.poidsAuto && POIDS.list.length ? ` · moyenne 7 jours du carnet nutrition (mis à jour ${new Date(POIDS.maj).toLocaleString("fr-FR", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })})` : ""}</p>
    <div class="fgrid"><label class="field" for="c-pa"><span>Source</span><select id="c-pa" data-cfg="poidsAuto"><option value="1"${CFG.poidsAuto ? " selected" : ""}>Carnet nutrition</option><option value="0"${CFG.poidsAuto ? "" : " selected"}>Saisie manuelle</option></select></label>
    <label class="field" for="c-nr"><span>Dépôt nutrition</span><input id="c-nr" data-cfg="nutriRepo" value="${esc(CFG.nutriRepo)}" autocapitalize="off"></label>
    <label class="field" for="c-pc"><span>${CFG.poidsAuto ? "Si indisponible (kg)" : "Poids (kg)"}</span><input id="c-pc" inputmode="decimal" data-cfg="poidsCorps" value="${esc(fmt(CFG.poidsCorps))}"></label></div>
    ${CFG.poidsAuto ? `<p class="muted small">Le jeton GitHub doit aussi avoir accès en lecture au dépôt <code>${esc(CFG.nutriRepo)}</code>.</p><div class="row"><button type="button" class="btn secondary" data-act="poids-maj">Mettre à jour le poids</button></div>` : ""}
    ${POIDS.err && CFG.poidsAuto ? `<div class="banner warn">${esc(POIDS.err)}</div>` : ""}</div>
    <div class="card"><h3>Calculs</h3><div class="fgrid">
    <label class="field wide" for="c-disq"><span>Disques disponibles (kg, séparés par des espaces)</span><input id="c-disq" data-cfg="disques" value="${esc(CFG.disques.map((d) => fmt(d)).join(" "))}"></label>
    <label class="field wide" for="c-barres"><span>Barres (nom = poids, une par ligne)</span><textarea id="c-barres" rows="3" data-cfg="barres">${esc(CFG.barres.map((b) => `${b.nom} = ${fmt(b.poids)}`).join("\n"))}</textarea></label>
    <label class="field" for="c-son"><span>Bip de fin de repos</span><select id="c-son" data-cfg="son"><option value="1"${CFG.son ? " selected" : ""}>Activé</option><option value="0"${CFG.son ? "" : " selected"}>Désactivé</option></select></label>
    </div></div>
    ${!NATIVE && /; wv\)/.test(navigator.userAgent) ? `<div class="banner warn">L'appli Android n'arrive pas à joindre ses fonctions natives : le minuteur fonctionne comme sur le web.</div>` : ""}
    ${NATIVE ? `<div class="card"><h3>Minuteur de l'appli Android</h3>
    <p class="muted small">La fin du repos est une notification Android : elle sonne et vibre même écran verrouillé.</p>
    <table class="data"><tbody>
      <tr><td>Notifications</td><td class="n">${NAT.perm === "granted" ? "autorisées" : NAT.perm === "?" ? "non vérifié" : "<b>refusées</b>"}</td></tr>
      <tr><td>Alarmes exactes</td><td class="n">${NAT.exact === true ? "autorisées" : NAT.exact === false ? "<b>refusées : notification retardée</b>" : "non vérifié"}</td></tr>
      <tr><td>Notification programmée</td><td class="n">${NAT.pending === null ? "—" : NAT.pending ? "oui" : "non"}</td></tr>
      ${NAT.error ? `<tr><td>Erreur</td><td class="n">${esc(NAT.error)}</td></tr>` : ""}
    </tbody></table>
    <div class="row wrap"><button type="button" class="btn secondary" data-act="nat-perm">Autoriser les notifications</button><button type="button" class="btn secondary" data-act="nat-exact">Autoriser les alarmes exactes</button><button type="button" class="btn secondary" data-act="nat-test">Tester (5 s)</button></div></div>` : ""}
    <div class="card"><h3>Données</h3>
    <div class="row wrap"><button type="button" class="btn secondary" data-act="export">Exporter (JSON)</button><button type="button" class="btn secondary" data-act="export-csv">Exporter (CSV)</button><label class="btn secondary" for="imp">Importer un JSON</label><input id="imp" type="file" accept="application/json,.json" hidden></div>
    <p class="muted small">Illustrations : animations 3D du projet, d'après le corps libre de droits <a href="http://www.makehumancommunity.org/">MakeHuman</a> (CC0) et les muscles de <a href="https://lifesciencedb.jp/bp3d/">BodyParts3D</a>, © The Database Center for Life Science, <a href="https://creativecommons.org/licenses/by/4.0/deed.fr">CC BY 4.0</a>, adaptés, dessins <a href="https://github.com/everkinetic/data">Everkinetic</a> (CC BY-SA 4.0), photos <a href="https://github.com/yuhonas/free-exercise-db">Free Exercise DB</a> (domaine public), cartes musculaires du projet <a href="https://github.com/wger-project/wger">wger</a> d'après Wikimedia Commons.</p>
    <p class="muted small">${NATIVE ? "Dans l'appli Android, les exports se font plutôt depuis la version web, sur ordinateur." : "Appli Android : à télécharger dans les Releases du dépôt. Sinon, menu ⋮ de Chrome → « Ajouter à l'écran d'accueil » ; pendant une séance l'écran reste allumé pour que le bip sonne."} Version ${APP_VERSION}${NATIVE ? " (Android)" : ""}.</p></div>`;
}

// ============================================================ Rendu et navigation
function parseRoute() {
  const raw = (location.hash || "#accueil").slice(1);
  const [r, p] = raw.split("/");
  UI.route = r || "accueil"; UI.param = p ? decodeURIComponent(p) : null;
}
function render() {
  parseRoute();
  const navKey = { seance: "accueil", programme: "accueil", apercu: "accueil", exercice: "exercices" }[UI.route] || UI.route;
  document.querySelectorAll("#nav a").forEach((a) => a.toggleAttribute("aria-current", false));
  const cur = document.querySelector(`#nav a[data-nav="${navKey}"]`); if (cur) cur.setAttribute("aria-current", "page");
  if (UI.route !== "programme") UI.progEdit = null;
  const views = {
    accueil: viewAccueil, seance: viewSeance, apercu: () => viewApercu(UI.param), historique: () => (UI.param ? viewSeanceDetail(UI.param) : viewHistorique()),
    exercices: viewExercices, exercice: () => viewExercice(UI.param), programme: () => viewProgramme(UI.param), outils: viewOutils, reglages: viewReglages, tableau: viewTableau
  };
  const html = (views[UI.route] || viewAccueil)();
  $("#main").innerHTML = html;
  if (UI.route === "seance") retablirCarte();
}
// ---- Cartes de la séance : UI.carte est l'indice de la carte affichée, gardé d'un affichage à l'autre.
/** Carte visée par un défilement lancé par l'appli : les cartes traversées en route ne comptent pas. */
let carteCible = null, carteArret = null, cartePosee = 0;
const carteVisible = (d) => (d.clientWidth ? Math.round(d.scrollLeft / d.clientWidth) : 0);
/** Retient la carte affichée, surligne sa vignette et la garde visible dans la bande. */
function marquerCarte(i, smooth = true) {
  const bande = $("#bande"); if (!bande) return;
  const v = bande.children[i]; if (!v) return;
  const change = UI.carte !== i || !v.classList.contains("vu"); UI.carte = i;
  if (!change) return;
  [...bande.children].forEach((b, k) => { b.classList.toggle("vu", k === i); b.toggleAttribute("aria-current", k === i); });
  bande.scrollTo({ left: v.offsetLeft - (bande.clientWidth - v.offsetWidth) / 2, behavior: smooth ? "smooth" : "instant" });
}
/** Hauteur de la zone : la plus haute des cartes de « de » à « a », et au moins l'écran, pour pouvoir balayer partout. */
function hauteurCartes(de, a) {
  const d = $("#cartes"); if (!d) return;
  const ecran = window.innerHeight - $("#top").offsetHeight - $("#nav").offsetHeight - 40;
  const h = Math.max(ecran, ...[...d.children].slice(de, a + 1).map((c) => c.offsetHeight));
  if (d.offsetHeight !== h) d.style.height = h + "px";
}
/** Après un affichage : remet la carte où elle était et suit les balayages. */
function retablirCarte() {
  const d = $("#cartes"); if (!d) return;
  const i = Math.max(0, Math.min(UI.carte || 0, d.children.length - 1));
  carteCible = null; clearTimeout(carteArret);
  hauteurCartes(i, i); d.scrollTo({ left: i * d.clientWidth, behavior: "instant" }); marquerCarte(i, false); cartePosee = i;
  d.addEventListener("scroll", suivreCartes, { passive: true });
  d.addEventListener("touchstart", () => { carteCible = null; }, { passive: true });
}
function suivreCartes() {
  const d = $("#cartes"); if (!d || !d.clientWidth) return;
  const p = d.scrollLeft / d.clientWidth;
  if (carteCible === null) { marquerCarte(Math.round(p)); hauteurCartes(Math.min(cartePosee, Math.floor(p)), Math.max(cartePosee, Math.ceil(p))); }
  clearTimeout(carteArret); carteArret = setTimeout(poserCarte, 120);
}
/** Le balayage est fini : la zone prend la hauteur de la carte et on remonte en haut si on a changé d'exercice. */
function poserCarte() {
  const d = $("#cartes"); if (!d || !d.clientWidth) return;
  const i = carteVisible(d); if (Math.abs(d.scrollLeft - i * d.clientWidth) > 2) return;
  const change = i !== cartePosee; carteCible = null; cartePosee = i;
  marquerCarte(i); hauteurCartes(i, i);
  if (change && window.scrollY > 0) window.scrollTo({ top: 0, behavior: "smooth" });
}
window.addEventListener("resize", () => {
  const d = $("#cartes"); if (!d || UI.route !== "seance") return;
  const i = UI.carte || 0; hauteurCartes(i, i); d.scrollTo({ left: i * d.clientWidth, behavior: "instant" });
});
window.addEventListener("hashchange", () => { $("#modal-root").innerHTML = ""; render(); window.scrollTo(0, 0); if (UI.route === "seance") setTimeout(() => focusCurrent(false), 50); });

// ============================================================ Actions
document.addEventListener("click", async (ev) => {
  const b = ev.target.closest("[data-act]"); if (!b) return;
  const act = b.dataset.act, xi = +b.dataset.x, si = +b.dataset.s;
  const X = DRAFT && DRAFT.exercices[xi];
  switch (act) {
    case "t-plus": return SEQ.on ? null : adjustTimer(15);
    case "t-minus": return SEQ.on ? endSequence(false) : adjustTimer(-15);
    case "t-go": return allerAuProchain();
    case "t-stop": if (SEQ.on) return endSequence(true); if (T.effort && DRAFT) { const c = currentSet(), e = c && exo(DRAFT.exercices[c.xi].exo); if (c && !isTemps(e) && !isInter(e)) { stopTimer(); return markNextSet(); } } return stopTimer();
    case "start": audioCtx(); return startSeance(b.dataset.id);
    case "start-dl": audioCtx(); return startSeance(b.dataset.id, true);
    case "start-rep": audioCtx(); return startSeance(b.dataset.id, "reprise");
    case "ap-mode": UI.apercuMode = { id: b.dataset.id, m: b.dataset.v }; return render();
    case "tab-prog": UI.tabProg = b.dataset.v; return render();
    case "theme": CFG.theme = b.dataset.v; saveCfg(); appliquerTheme(); { const sc = window.scrollY; render(); window.scrollTo(0, sc); } return;
    case "upd-web": return reloadLatest();
    case "upd-apk": return installApk();
    case "upd-check": toast("Vérification…"); await checkUpdates(true); render(); return toast(webUpdate() || apkUpdate() ? "Une mise à jour est disponible" : "Tout est à jour");
    case "sem": UI.semaine = Math.min(0, (UI.semaine || 0) + num(b.dataset.v)); return render();
    case "poids-maj": POIDS.maj = 0; b.disabled = true; await fetchPoids(); toast(POIDS.err ? POIDS.err : `Poids mis à jour : ${fmt(poidsActuel(), 1)} kg`); return render();
    case "s-ok": {
      audioCtx(); wakeLock(true);
      const z = X.series[si], e = exo(X.exo);
      if (z.ok) { z.ok = false; UI.rirOpen = null; saveDraft(); return render(); }
      if ((isTemps(e) || isInter(e)) && z.t !== "E") return startSequence(phasesFor(e, z), () => validateSet(xi, si), xi);
      return validateSet(xi, si);
    }
    case "s-rir": { const z = X.series[si], v = +b.dataset.v; z.rir = z.rir === v ? undefined : v; UI.rirOpen = null; saveDraft(); const sc = window.scrollY; render(); window.scrollTo(0, sc); if (UI.focusPending && z.rir !== undefined) { UI.focusPending = false; setTimeout(() => focusCurrent(), 450); } return; }
    case "s-rir-open": { const k = xi + "-" + si; UI.rirOpen = UI.rirOpen === k ? null : k; const sc = window.scrollY; render(); window.scrollTo(0, sc); return; }
    case "x-warm": { ajouterEchauffement(X); saveDraft(); const sc = window.scrollY; render(); window.scrollTo(0, sc); return; }
    case "epingle": return epingler(b.dataset.exo);
    case "grimpe": return noterGrimpe();
    case "gr-v": { UI.gr[b.dataset.k] = b.dataset.k === "type" ? b.dataset.v : +b.dataset.v; b.parentElement.querySelectorAll("button").forEach((q) => q.setAttribute("aria-pressed", q === b)); return; }
    case "gr-del": {
      const g = DB.grimpe.find((q) => q.id === b.dataset.id); if (!g) return;
      const ok = await modal("Supprimer cette sortie ?", `<p>${esc(grimpeTxt(g))}, ${esc(dateLong(g.date))}.</p>`, [{ label: "Annuler", cls: "secondary", value: false }, { label: "Supprimer", cls: "danger", value: true }]);
      if (ok) { DB.grimpe = DB.grimpe.filter((q) => q.id !== g.id); META.grMod = META.grMod.filter((q) => q !== g.id); if (!META.grDel.includes(g.id)) META.grDel.push(g.id); saveDB(); scheduleSync(); render(); }
      return;
    }
    case "x-go": { UI.focusPending = false; scrollToExo(xi); return; }
    case "f-tab": { UI.ficheTab = b.dataset.v; const c = b.closest("[data-fiche]"); if (c) { c.outerHTML = ficheOnglets(c.dataset.fiche, c.dataset.page === "1"); const m = $("#modal-root .modal"); if (m) m.scrollTop = 0; } return; }
    case "cal": UI.mois = Math.min(0, (UI.mois || 0) + num(b.dataset.v)); { const sc = window.scrollY; render(); window.scrollTo(0, sc); } return;
    case "s-type": { const z = X.series[si]; z.t = z.t === "E" ? "T" : "E"; saveDraft(); return render(); }
    case "s-prev": { const p = serieAvant(prevSetsOf(X.exo), X.series, si), k = vKey(exo(X.exo)); if (p) { X.series[si].kg = p.kg; X.series[si][k] = p[k]; saveDraft(); render(); } return; }
    case "s-add": { const e = exo(X.exo), k = vKey(e), l = X.series[X.series.length - 1] || { kg: 0, [k]: e.min }; X.series.push({ t: "T", kg: l.kg, [k]: l[k], ok: false }); saveDraft(); return render(); }
    case "s-del": { X.series.pop(); saveDraft(); return render(); }
    case "x-diff": { const v = +b.dataset.v; X.difficulte = X.difficulte === v ? null : v; saveDraft(); return render(); }
    case "x-skip": { X.saute = !X.saute; saveDraft(); return render(); }
    case "x-menu": {
      const r = await modal(exo(X.exo).nom, `<p class="muted small">Que veux-tu faire avec cet exercice ?</p>`, [
        { label: "Ajouter l'échauffement", cls: "secondary", value: "warm" }, { label: exo(X.exo).epingle ? "Modifier la note épinglée" : "Épingler une note", cls: "secondary", value: "note" }, { label: X.saute ? "Reprendre" : "Pas fait aujourd'hui", cls: "secondary", value: "skip" },
        { label: "Remplacer", cls: "secondary", value: "swap" }, { label: "Retirer de la séance", cls: "danger", value: "remove" }]);
      if (r === "warm") ajouterEchauffement(X);
      if (r === "note") return epingler(X.exo);
      if (r === "skip") X.saute = !X.saute;
      if (r === "remove") DRAFT.exercices.splice(xi, 1);
      if (r === "swap") { const id = await pickExercise("Remplacer par", DRAFT.exercices.map((q) => q.exo)); if (id) DRAFT.exercices[xi] = newDraftExo(id, X.bloc, X.series.filter((q) => q.t !== "E").length, draftMode()); }
      saveDraft(); return render();
    }
    case "x-add": { const id = await pickExercise("Ajouter un exercice", DRAFT.exercices.map((q) => q.exo)); if (id) { DRAFT.exercices.push(newDraftExo(id, "", 3, draftMode())); UI.carte = DRAFT.exercices.length - 1; saveDraft(); render(); } return; }
    case "finish": return finishSeance();
    case "abandon": {
      const ok = await modal("Abandonner la séance ?", "<p>Rien ne sera enregistré.</p>", [{ label: "Non", cls: "secondary", value: false }, { label: "Abandonner", cls: "danger", value: true }]);
      if (ok) { if (SEQ.on) endSequence(false); DRAFT = null; saveDraft(); stopTimer(); wakeLock(false); location.hash = "#accueil"; }
      return;
    }
    case "del-seance": {
      const s = DB.seances.find((q) => q.id === b.dataset.id);
      const ok = await modal("Supprimer la séance ?", `<p>La séance ${s.num} du ${esc(dateLong(s.date))} sera retirée du carnet et du dépôt.</p>`, [{ label: "Annuler", cls: "secondary", value: false }, { label: "Supprimer", cls: "danger", value: true }]);
      if (ok) { DB.seances = DB.seances.filter((q) => q.id !== s.id); saveDB(); markSeanceDeleted(s.id); location.hash = "#historique"; }
      return;
    }
    case "new-prog": {
      const p = { id: "prog-" + uid(), nom: "Nouveau programme", items: [] };
      DB.programmes.push(p); saveDB(); location.hash = "#programme/" + p.id; return;
    }
    case "p-up": case "p-down": { const i = +b.dataset.i, j = act === "p-up" ? i - 1 : i + 1; const it = UI.progEdit.items; [it[i], it[j]] = [it[j], it[i]]; return render(); }
    case "p-del": { UI.progEdit.items.splice(+b.dataset.i, 1); return render(); }
    case "p-add": { const id = await pickExercise("Ajouter au programme", UI.progEdit.items.map((q) => q.exo)); if (id) { UI.progEdit.items.push({ exo: id, bloc: "", series: exo(id).series || 3 }); render(); } return; }
    case "p-save": {
      const p = UI.progEdit; p.items.forEach((it) => { it.series = Math.max(1, Math.round(num(it.series))); });
      DB.programmes = DB.programmes.map((q) => (q.id === p.id ? p : q)); UI.progEdit = null; saveDB(); markProg(); toast("Programme enregistré."); location.hash = "#accueil"; return;
    }
    case "p-remove": {
      const ok = await modal("Supprimer ce programme ?", "<p>Les séances déjà faites restent dans l'historique.</p>", [{ label: "Annuler", cls: "secondary", value: false }, { label: "Supprimer", cls: "danger", value: true }]);
      if (ok) { DB.programmes = DB.programmes.filter((q) => q.id !== UI.progEdit.id); UI.progEdit = null; saveDB(); markProg(); location.hash = "#accueil"; }
      return;
    }
    case "new-exo": {
      let base = "nouvel-exercice", id = base, k = 2; while (DB.exercices.some((q) => q.id === id)) id = base + "-" + k++;
      DB.exercices.push({ id, nom: "Nouvel exercice", mode: "charge", min: 8, max: 12, incr: 2, repos: 90, unite: "" }); saveDB(); markProg();
      location.hash = "#exercice/" + id; return;
    }
    case "save-exo": {
      const e = DB.exercices.find((q) => q.id === b.dataset.id);
      e.nom = $("#e-nom").value.trim() || e.nom; e.mode = $("#e-mode").value; e.min = Math.max(1, Math.round(num($("#e-min").value))); e.max = Math.max(e.min, Math.round(num($("#e-max").value)));
      e.incr = Math.max(0, num($("#e-incr").value)); e.repos = Math.max(0, Math.round(num($("#e-repos").value))); e.unite = $("#e-unite").value.trim(); if ($("#e-paire")) e.paire = $("#e-paire").checked;
      if ($("#e-trav")) { e.travail = Math.max(1, Math.round(num($("#e-trav").value))); e.pause = Math.max(1, Math.round(num($("#e-pause").value))); }
      saveDB(); markProg(); toast("Exercice enregistré."); return render();
    }
    case "save-obj": {
      const e = DB.exercices.find((q) => q.id === b.dataset.id); if (!e) return;
      const kg = $("#o-kg").value.trim(), v = $("#o-reps").value.trim(), d = $("#o-date").value;
      if (!v && !d && !kg) { delete e.objectif; saveDB(); markProg(); toast("Objectif supprimé."); return render(); }
      if (!v || !d) { toast("Indique au moins les reps et la date."); return; }
      const nv = { kg: num(kg), reps: Math.round(num(v)), date: d };
      const old = e.objectif;
      if (old && old.debut) nv.debut = old.debut;
      if (!nv.debut) {
        // Point de départ : la meilleure série de la dernière séance (ou rien si l'exercice n'a jamais été fait).
        const h = historyOf(e.id), last = h.length ? h[h.length - 1] : null, z = last && meilleureSerie(last.x.series, e, last.s.pc);
        if (z) nv.debut = { kg: num(z.kg), reps: num(z[vKey(e)]), date: todayISO() };
      }
      e.objectif = nv; saveDB(); markProg(); toast("Objectif enregistré."); return render();
    }
    case "img-show": return showExoImage(exo(b.dataset.exo));
    case "fiche": return ouvrirFiche(b.dataset.exo);
    case "mz": {
      const e = DB.exercices.find((q) => q.id === b.dataset.id), k = b.dataset.k, m = JSON.parse(JSON.stringify(musclesOf(e)));
      if (m.p.includes(k)) { m.p = m.p.filter((x) => x !== k); m.s.push(k); } else if (m.s.includes(k)) m.s = m.s.filter((x) => x !== k); else m.p.push(k);
      e.muscles = m; saveDB(); markProg(); const sc = window.scrollY; render(); window.scrollTo(0, sc); return;
    }
    case "pick-img": {
      const e = DB.exercices.find((q) => q.id === b.dataset.id); const id = await pickImage(e);
      if (id === null || id === undefined) return;
      e.image = id;
      if (!e.muscles && !MUSCLES_DEFAUT[e.id]) { const c = (await catalogue()).find((x) => x.id === id); if (c) { const zs = [...new Set(c.m.map((m) => VERS_ZONE[m]).filter(Boolean))]; e.muscles = { p: zs, s: [] }; } }
      saveDB(); markProg(); return render();
    }
    case "nat-perm": NAT.ready = false; await nativeSetup(); toast("Notifications : vérifié."); return render();
    case "nat-exact": { const ln = nativeLN(); try { if (ln && ln.changeExactNotificationSetting) await ln.changeExactNotificationSetting(); } catch (e) {} NAT.ready = false; await nativeSetup(); return render(); }
    case "nat-test": { NAT.ready = false; await nativeSetup(); T.label = "Test du minuteur"; await nativeSchedule(5); render(); toast(NAT.error ? "Échec : " + NAT.error : "Notification dans 5 secondes : tu peux verrouiller l'écran."); return; }
    case "gh-test": {
      if (!CFG.token) { toast("Colle d'abord ton jeton GitHub."); return; }
      b.disabled = true; setSyncText("Test de la connexion…");
      try { await ghTest(); toast("Connexion GitHub OK."); await sync(); } catch (e) { META.lastError = e.message; saveDB(); setSyncText(e.message, true); }
      return render();
    }
    case "export": return downloadFile("carnet-musculation.json", JSON.stringify({ version: 1, ...DB }, null, 1), "application/json");
    case "export-csv": {
      const rows = [["Séance", "Date", "Bloc", "Exercice", "Type", "Charge (kg)", "Reps", "Secondes", "Reps en réserve", "Difficulté", "Remarque"]];
      sortedSeances().reverse().forEach((s) => s.exercices.forEach((x) => x.series.forEach((z) => rows.push([s.num, s.date, x.bloc, exo(x.exo).nom, z.t === "E" ? "Échauffement" : "Travail", fmt(z.kg), z.reps ?? "", z.sec ?? "", z.rir ?? "", diffOf(x) ?? "", x.note || ""]))));
      return downloadFile("carnet-musculation.csv", "﻿" + rows.map((r) => r.map((c) => `"${String(c ?? "").replace(/"/g, '""')}"`).join(";")).join("\r\n"), "text/csv");
    }
  }
});
function downloadFile(name, content, type) {
  const url = URL.createObjectURL(new Blob([content], { type }));
  const a = document.createElement("a"); a.href = url; a.download = name; document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 2000);
}

document.addEventListener("input", (ev) => {
  const t = ev.target;
  if (t.dataset.bind && DRAFT) {
    const k = t.dataset.bind;
    if (k === "date") DRAFT.date = t.value;
    else {
      const X = DRAFT.exercices[+t.dataset.x];
      if (k === "note") X.note = t.value;
      else X.series[+t.dataset.s][k] = k === "reps" || k === "sec" ? Math.max(0, Math.round(num(t.value))) : num(t.value);
    }
    saveDraft();
  }
  if (t.dataset.pbind && UI.progEdit) {
    const k = t.dataset.pbind;
    if (k === "nom") UI.progEdit.nom = t.value; else UI.progEdit.items[+t.dataset.i][k] = t.value;
  }
  if (t.dataset.tool) {
    UI[t.dataset.tool] = t.dataset.tool === "plateBar" ? +t.value : t.value;
    const barre = CFG.barres[UI.plateBar ?? 0] || { poids: 20 };
    const out = $("#plate-out"); if (out) out.innerHTML = plateHtml(UI.plateTarget ?? 52, barre.poids);
    const ro = $("#rm-out"); if (ro && t.dataset.tool.startsWith("rm")) ro.innerHTML = rmHtml(UI.rmKg ?? 48, UI.rmReps ?? 10);
  }
  if (t.dataset.cfg) {
    const k = t.dataset.cfg;
    if (k === "disques") CFG.disques = t.value.split(/[\s;]+/).map(num).filter((d) => d > 0);
    else if (k === "barres") CFG.barres = t.value.split("\n").map((l) => { const [n, p] = l.split("="); return { nom: (n || "").trim(), poids: num(p) }; }).filter((b) => b.nom && b.poids > 0);
    else if (k === "poidsCorps") CFG.poidsCorps = num(t.value);
    else if (k === "son") CFG.son = t.value === "1";
    else if (k === "poidsAuto") { CFG.poidsAuto = t.value === "1"; saveCfg(); render(); return; }
    else CFG[k] = t.value.trim();
    saveCfg();
  }
});
document.addEventListener("change", async (ev) => {
  const t = ev.target;
  if (t.dataset.tool === "plateBar") { UI.plateBar = +t.value; render(); }
  if (t.id === "imp" && t.files && t.files[0]) {
    try {
      const j = JSON.parse(await t.files[0].text());
      if (!Array.isArray(j.seances) || !Array.isArray(j.exercices)) throw new Error("format");
      const ok = await modal("Importer ce fichier ?", `<p>${j.seances.length} séances et ${j.exercices.length} exercices remplaceront le carnet de ce téléphone, puis seront envoyés sur GitHub.</p>`, [{ label: "Annuler", cls: "secondary", value: false }, { label: "Importer", value: true }]);
      if (ok) { DB = { exercices: j.exercices, programmes: j.programmes || [], seances: j.seances, grimpe: Array.isArray(j.grimpe) ? j.grimpe : DB.grimpe }; META.modIds = DB.seances.map((s) => s.id); META.grMod = DB.grimpe.map((g) => g.id); META.dirtyProg = true; saveDB(); scheduleSync(100); render(); toast("Carnet importé."); }
    } catch (e) { toast("Ce fichier n'est pas un export du carnet."); }
    t.value = "";
  }
});
window.addEventListener("online", () => scheduleSync(500));

// ============================================================ Démarrage
/** Ajoute une fois deux exercices d'exemple (gainage au temps, poutre en intervalles) à la bibliothèque. */
function ajouterExemples() {
  if (!DB.exercices.length || CFG.exemples15) return;
  const ex = [
    { id: "gainage-planche", nom: "Gainage planche", mode: "temps", min: 30, max: 60, incr: 0, repos: 60, unite: "Sur les avant-bras, corps aligné", muscles: { p: ["abdos"], s: ["obliques", "deltoides-ant"] } },
    { id: "poutre-repeaters", nom: "Suspensions à la poutre (repeaters)", mode: "intervalles", min: 6, max: 6, incr: 2, repos: 180, travail: 7, pause: 3, unite: "Préhension semi-arquée, 20 mm ; lest + ou assistance −", image: "_carte", muscles: { p: ["brachial"], s: ["dorsaux"] } }
  ].filter((e) => !DB.exercices.some((q) => q.id === e.id));
  if (ex.length) { DB.exercices.push(...ex); saveDB(); markProg(); }
  CFG.exemples15 = true; saveCfg();
}
// ============================================================ Mises à jour (sans passer par GitHub)
// 1) L'appli elle-même (pages, dessins…) : comparée à la version publiée sur GitHub Pages, rechargée d'un toucher.
// 2) La coque Android (APK) : comparée à la dernière release « android » du dépôt, téléchargée d'un toucher.
const APP_REPO = "Hiluluk-Elerias/Carnet-de-musculation";
const UPD = { web: null, apkInstalled: null, apkName: "", apkLatest: null, apkUrl: null, checked: false, busy: false };
const cmpVer = (a, b) => { const x = String(a).split(".").map(Number), y = String(b).split(".").map(Number); for (let i = 0; i < 3; i++) { if ((x[i] || 0) !== (y[i] || 0)) return (x[i] || 0) - (y[i] || 0); } return 0; };
async function checkUpdates(force = false) {
  if (UPD.busy) return; UPD.busy = true;
  const c = (() => { try { return JSON.parse(localStorage.getItem("cm.upd") || "null"); } catch (e) { return null; } })();
  if (!force && c && Date.now() - c.t < 3 * 3600e3) Object.assign(UPD, { web: c.web, apkLatest: c.apkLatest, apkUrl: c.apkUrl });
  else {
    try { const t = await (await fetch("app.js?v=" + Date.now(), { cache: "no-store" })).text(); const m = t.match(/APP_VERSION = "([\d.]+)"/); if (m) UPD.web = m[1]; } catch (e) {}
    if (NATIVE) {
      try {
        const r = await fetch(`https://api.github.com/repos/${APP_REPO}/releases/tags/android`, { cache: "no-store" });
        if (r.ok) { const j = await r.json(), m = String(j.name || "").match(/1\.(\d+)/), a = (j.assets || []).find((x) => /\.apk$/.test(x.name)); UPD.apkLatest = m ? +m[1] : null; UPD.apkUrl = a ? a.browser_download_url : null; }
      } catch (e) {}
    }
    try { localStorage.setItem("cm.upd", JSON.stringify({ t: Date.now(), web: UPD.web, apkLatest: UPD.apkLatest, apkUrl: UPD.apkUrl })); } catch (e) {}
  }
  if (NATIVE) { try { const A = (window.Capacitor.Plugins && window.Capacitor.Plugins.App) || window.Capacitor.registerPlugin("App"); const info = await A.getInfo(); UPD.apkInstalled = parseInt(info.build, 10) || null; UPD.apkName = info.version || ""; } catch (e) {} }
  UPD.checked = true; UPD.busy = false;
  if ((webUpdate() || apkUpdate()) && !DRAFT && (UI.route === "accueil" || UI.route === "reglages")) render();
}
const webUpdate = () => !!(UPD.web && cmpVer(UPD.web, APP_VERSION) > 0);
const apkUpdate = () => !!(NATIVE && UPD.apkInstalled && UPD.apkLatest && UPD.apkLatest > UPD.apkInstalled && UPD.apkUrl);
async function reloadLatest() {
  toast("Mise à jour…");
  try { const reg = await navigator.serviceWorker.getRegistration(); if (reg) await reg.update(); } catch (e) {}
  try { const ks = await caches.keys(); await Promise.all(ks.filter((k) => k !== "carnet-images").map((k) => caches.delete(k))); } catch (e) {}
  try { localStorage.removeItem("cm.upd"); } catch (e) {}
  location.replace(location.pathname + "?maj=" + Date.now() + (location.hash || ""));
}
function installApk() { if (UPD.apkUrl) window.location.href = UPD.apkUrl; }  // Android télécharge l'APK : « Ouvrir » puis « Installer »
function updateBanner() {
  let h = "";
  if (webUpdate()) h += `<div class="card upd"><div class="grow"><b>Nouvelle version du carnet (${esc(UPD.web)})</b><div class="muted small">Tu as la ${esc(APP_VERSION)}. Tes séances ne bougent pas.</div></div><button type="button" class="btn" data-act="upd-web">Mettre à jour</button></div>`;
  if (apkUpdate()) h += `<div class="card upd"><div class="grow"><b>Nouvelle version de l'appli Android (1.${UPD.apkLatest})</b><div class="muted small">Touche « Installer », puis « Ouvrir » et « Installer » quand Android le propose. Tes données ne bougent pas.</div></div><button type="button" class="btn" data-act="upd-apk">Installer</button></div>`;
  return h;
}
function updateCard() {
  const web = UPD.web ? (webUpdate() ? `dernière publiée : <b>${esc(UPD.web)}</b>` : "à jour") : "pas encore vérifiée";
  const apk = NATIVE ? `<p class="small">Appli Android installée : ${UPD.apkInstalled ? "1." + UPD.apkInstalled : esc(UPD.apkName || "?")}${UPD.apkLatest ? ` · dernière publiée : 1.${UPD.apkLatest}` : ""}</p>` : "";
  return `<div class="card"><h3>Mises à jour</h3>
    <p class="small">Carnet : version ${esc(APP_VERSION)} · ${web}</p>${apk}
    <p class="muted small">Le carnet se met normalement à jour tout seul au lancement. Ce bouton force la dernière version publiée${NATIVE ? " ; l'appli Android elle-même n'a besoin d'être réinstallée que rarement" : ""}.</p>
    <div class="row wrap"><button type="button" class="btn secondary" data-act="upd-check">Vérifier</button><button type="button" class="btn${webUpdate() ? "" : " secondary"}" data-act="upd-web">Recharger la dernière version</button>${apkUpdate() ? '<button type="button" class="btn" data-act="upd-apk">Installer la nouvelle appli Android</button>' : ""}</div></div>`;
}

/** Garde les animations des programmes sur le téléphone (en Wi-Fi seulement), pour les voir sans réseau à la salle. */
async function garderAnimations() {
  const c = navigator.connection || {};
  if (!("caches" in window) || c.saveData || c.type === "cellular") return;
  await chargerFiches();
  try {
    const cache = await caches.open("carnet-images");
    for (const id of new Set(DB.programmes.flatMap((p) => (p.items || []).map((it) => it.exo)))) {
      const a = animOf(id); if (!a) continue;
      for (const u of [vignetteOf(a), a]) if (!(await cache.match(u))) await cache.add(u);
    }
    // animations remplacées depuis : on libère la place
    const utiles = new Set(Object.keys(FICHES).filter(animOf).flatMap((id) => [animOf(id), vignetteOf(animOf(id))]).map((u) => new URL(u, location.href).href));
    if (utiles.size) for (const r of await cache.keys()) if (!utiles.has(r.url)) await cache.delete(r);
  } catch (e) {}
}
async function boot() {
  if ("serviceWorker" in navigator) { try { await navigator.serviceWorker.register("sw.js"); } catch (e) {} }
  // Premier lancement sans données : on récupère le carnet du dépôt si un jeton est déjà là,
  // sinon on démarre avec le programme d'exemple livré avec l'appli.
  if (!DB.exercices.length && !CFG.token) {
    try { const r = await fetch("demarrage.json", { cache: "no-store" }); if (r.ok) { const j = await r.json(); DB = { exercices: j.exercices, programmes: j.programmes, seances: j.seances || [], grimpe: j.grimpe || [] }; saveDB(); } } catch (e) {}
  }
  if (!CFG.token) ajouterExemples();
  render(); focusCurrent(false);
  chargerFiches().then(() => { if (UI.route !== "seance" || !document.activeElement || document.activeElement === document.body) render(); });
  if (DRAFT) wakeLock(true);
  if (NATIVE) {
    nativeSetup();
    try {
      const App = (window.Capacitor.Plugins && window.Capacitor.Plugins.App) || window.Capacitor.registerPlugin("App");
      App.addListener("backButton", () => { if ($("#modal-root").innerHTML) { $("#modal-root").innerHTML = ""; return; } if (location.hash && location.hash !== "#accueil") history.back(); else App.minimizeApp ? App.minimizeApp() : App.exitApp(); });
    } catch (e) {}
  }
  if (CFG.token) sync(); else setSyncText(pendingCount() ? "Non synchronisé" : "Sur ce téléphone seulement");
  setTimeout(() => checkUpdates(), 2500);
  setTimeout(garderAnimations, 6000);
  document.addEventListener("visibilitychange", () => { if (!document.hidden) checkUpdates(); });
  if (/[?&]maj=/.test(location.search)) { history.replaceState(null, "", location.pathname + location.hash); toast(`Carnet à jour : version ${APP_VERSION}`); }
}
boot();
