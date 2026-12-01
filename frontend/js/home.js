// Home tab: the start page. "Welcome back, Matteo." with three shortcuts: talk in the language being
// learned, the cards due, and the mistake to work on (the most frequent one not fixed yet).
import { api, USE_MOCK } from "./api.js";
import { getInterfaceLanguage, getLanguage, getLearner, getLearnerId, isNewProfile, setInterfaceLanguage } from "./app.js";
import { langName, onUiLanguageChange, t } from "./i18n.js";

const $ = (id) => document.getElementById(id);
let homeRequest = 0;

function renderGreeting() {
  const title = $("home-title");
  title.textContent = t(isNewProfile() ? "home_welcome" : "home_welcome_back", {
    name: getLearner()?.name || "",
  });
}

export async function loadHome() {
  const request = ++homeRequest;
  $("home-cards").inert = true;
  $("home-cards").setAttribute("aria-busy", "true");
  renderGreeting();
  const language = getLanguage();
  const lang = langName(language, { inSentence: true });
  $("home-talk").textContent = t("home_talk", { lang });
  $("home-review").textContent = "";
  $("home-focus").textContent = "";
  $("home-status").classList.add("hidden");
  try {
    const [p, due] = await Promise.all([api.progress(getLearnerId(), language), api.dueCards(getLearnerId())]);
    if (request !== homeRequest) return;
    const n = due.due_count;
    $("home-review").textContent = n ? t(n === 1 ? "home_due_one" : "home_due_other", { n }) : t("home_due_none");
    const focus = p.top_errors.find((e) => !e.fixed);
    $("home-focus").textContent = focus ? focus.rule : t("home_focus_none");
  } catch (e) {
    if (request !== homeRequest) return;
    $("home-status").textContent = t("err_prefix") + e.message;
    $("home-status").classList.remove("hidden");
  } finally {
    if (request === homeRequest) {
      $("home-cards").inert = false;
      $("home-cards").setAttribute("aria-busy", "false");
    }
  }
}

onUiLanguageChange(() => {
  $("interface-language").value = getInterfaceLanguage();
  if (!$("tab-home").classList.contains("hidden") && getLearnerId()) loadHome();
});

$("interface-language").addEventListener("change", (event) => setInterfaceLanguage(event.target.value));

if (USE_MOCK) $("home-api-settings").classList.add("hidden");
const saved = api.personalProvider();
if (saved) $("personal-provider").value = saved;
$("personal-api-status").textContent = saved ? t("api_active", { provider: saved }) : "";
const savedVoice = api.personalVoice();
if (savedVoice) $("personal-voice-provider").value = savedVoice.provider;
function updateVoiceFields() {
  const choice = $("personal-voice-provider").value;
  for (const element of document.querySelectorAll(".voice-key-field")) element.hidden = !["openai", "elevenlabs"].includes(choice);
  for (const element of document.querySelectorAll(".voice-elevenlabs-field")) element.hidden = choice !== "elevenlabs";
  $("voice-openai-hint").hidden = choice !== "openai";
  $("personal-voice-key").required = choice === "elevenlabs" && savedVoice?.provider !== "elevenlabs";
  $("personal-voice-id").required = choice === "elevenlabs" && !savedVoice?.voiceId;
}
$("personal-voice-provider").addEventListener("change", updateVoiceFields);
updateVoiceFields();
$("personal-voice-status").textContent = savedVoice ? t("voice_active", { voice: savedVoice.provider === "elevenlabs" ? `ElevenLabs (${savedVoice.voiceId})` : savedVoice.provider === "openai" ? "OpenAI" : "browser" }) : "";
$("personal-env-file").addEventListener("change", async () => {
  const file = $("personal-env-file").files[0];
  if (!file) return;
  if (file.size > 16384) { $("personal-api-status").textContent = t("api_file_invalid"); return; }
  const content = await file.text();
  const values = Object.fromEntries(content.split(/\r?\n/).map(line => {
    const match = line.match(/^\s*(?:export\s+)?([A-Z_]+)\s*=\s*(.*)\s*$/);
    return match ? [match[1], match[2].trim().replace(/^(["'])(.*)\1$/, "$2")] : [];
  }).filter(pair => pair.length === 2));
  const provider = values.AI_PROVIDER?.toLowerCase() || (values.OPENAI_API_KEY ? "openai" : "openrouter");
  const key = values[provider === "openai" ? "OPENAI_API_KEY" : "OPENROUTER_API_KEY"];
  if (!["openai", "openrouter"].includes(provider) || !key) { $("personal-api-status").textContent = t("api_file_invalid"); return; }
  $("personal-provider").value = provider;
  $("personal-api-key").value = key;
  $("personal-api-status").textContent = t("api_file_ready");
  if (values.ELEVENLABS_API_KEY && values.ELEVENLABS_VOICE_ID) {
    $("personal-voice-provider").value = "elevenlabs";
    updateVoiceFields();
    $("personal-voice-key").value = values.ELEVENLABS_API_KEY;
    $("personal-voice-id").value = values.ELEVENLABS_VOICE_ID;
    $("personal-voice-status").textContent = t("voice_file_ready");
  }
});
$("personal-api-form").addEventListener("submit", (event) => {
  event.preventDefault();
  try {
    const provider = $("personal-provider").value;
    const key = $("personal-api-key").value.trim();
    const voiceKey = $("personal-voice-key").value.trim();
    const voiceId = $("personal-voice-id").value.trim();
    api.setPersonalKey(provider, key);
    if (voiceKey || voiceId) api.setPersonalVoice("elevenlabs", voiceKey, voiceId);
    $("personal-api-key").value = "";
    $("personal-voice-key").value = "";
    $("personal-api-status").textContent = t("api_active", { provider });
    window.location.reload();
  } catch (error) {
    $("personal-api-status").textContent = error.message;
  }
});
$("personal-api-clear").addEventListener("click", () => {
  api.clearPersonalKey();
  $("personal-api-key").value = "";
  $("personal-api-status").textContent = t("api_cleared");
  window.location.reload();
});
$("personal-voice-form").addEventListener("submit", (event) => {
  event.preventDefault();
  const choice = $("personal-voice-provider").value;
  try {
    if (choice === "auto") api.clearPersonalVoice();
    else {
      const saved = api.personalVoice();
      const key = $("personal-voice-key").value.trim() || (saved?.provider === choice ? saved.key : "");
      const voiceId = choice === "elevenlabs" ? $("personal-voice-id").value.trim() || (saved?.provider === choice ? saved.voiceId : "") : "";
      api.setPersonalVoice(choice, key, voiceId);
    }
    $("personal-voice-key").value = "";
    $("personal-voice-status").textContent = t("voice_active", { voice: choice });
    window.location.reload();
  } catch (error) {
    $("personal-voice-status").textContent = error.message;
  }
});
$("personal-voice-clear").addEventListener("click", () => {
  api.clearPersonalVoice();
  $("personal-voice-key").value = "";
  $("personal-voice-status").textContent = t("voice_cleared");
  window.location.reload();
});
