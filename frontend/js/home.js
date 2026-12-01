// Home shows the selected providers immediately; optional usage details load separately.
import { api, USE_MOCK } from "./api.js";
import { getInterfaceLanguage, getLearner, getLearnerId, isNewProfile, setInterfaceLanguage } from "./app.js";
import { getLocale, onUiLanguageChange, t } from "./i18n.js";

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
  renderGreeting();
  const chat = api.personalProvider();
  const voice = api.personalVoice()?.provider || (chat === "openai" ? "openai" : chat === "openrouter" ? "browser" : "auto");
  $("home-chat-provider").textContent = chat ? chat === "openai" ? "OpenAI" : "OpenRouter" : t("home_no_key");
  $("home-voice-provider").textContent = voice === "elevenlabs" ? "ElevenLabs" : voice === "openai" ? "OpenAI" : voice === "browser" ? t("voice_browser") : t("home_voice_auto");
  setStatus("home-chat-status", chat ? t("home_configured") : t("home_disconnected"), !chat);
  setStatus("home-voice-status", voice === "browser" ? t("home_browser_ready") : voice === "auto" ? t("home_automatic") : t("home_configured"), false);
  $("home-chat-usage").textContent = chat ? "" : t("home_add_key");
  $("home-voice-usage").textContent = voice === "browser" ? t("home_browser_free") : "";
  if (voice === "auto") $("home-voice-usage").textContent = t("home_voice_auto_usage");
  for (const id of ["home-chat-usage", "home-voice-usage"]) {
    const element = $(id);
    if ((id === "home-chat-usage" && chat === "openrouter") || (id === "home-voice-usage" && voice === "elevenlabs")) {
      element.replaceChildren();
      const spinner = document.createElement("span");
      spinner.className = "app-loading-spinner";
      spinner.setAttribute("aria-hidden", "true");
      element.append(spinner, t("home_usage_loading"));
    }
  }
  if (chat === "openai") $("home-chat-usage").textContent = t("home_openai_usage");
  if (voice === "openai") $("home-voice-usage").textContent = t("home_openai_voice_usage");
  if (USE_MOCK) {
    if (chat === "openrouter") $("home-chat-usage").textContent = t("home_usage_unavailable");
    if (voice === "elevenlabs") $("home-voice-usage").textContent = t("home_usage_unavailable");
    return;
  }
  if (chat !== "openrouter" && voice !== "elevenlabs") return;
  try {
    const usage = await api.providerUsage();
    if (request !== homeRequest) return;
    if (chat === "openrouter") $("home-chat-usage").textContent = describeOpenRouter(usage.chat);
    if (voice === "elevenlabs") $("home-voice-usage").textContent = describeElevenLabs(usage.voice);
    if (chat === "openrouter") setStatus("home-chat-status", t(usage.chat?.status === "ok" ? "home_connected" : "home_unverified"), usage.chat?.status !== "ok");
    if (voice === "elevenlabs") setStatus("home-voice-status", t(usage.voice?.status === "ok" ? "home_connected" : "home_unverified"), usage.voice?.status !== "ok");
  } catch (e) {
    if (request !== homeRequest) return;
    if (chat === "openrouter") $("home-chat-usage").textContent = t("home_usage_unavailable");
    if (voice === "elevenlabs") $("home-voice-usage").textContent = t("home_usage_unavailable");
  }
}

function setStatus(id, value, offline) {
  $(id).textContent = value;
  $(id).classList.toggle("is-offline", offline);
}

function describeOpenRouter(data) {
  if (data?.status !== "ok") return t("home_usage_unavailable");
  const currency = (value) => new Intl.NumberFormat(getLocale(), { style: "currency", currency: "USD" }).format(value);
  if (typeof data.free_requests?.remaining === "number" && typeof data.free_requests?.limit === "number")
    return t("home_requests_of_max", { remaining: data.free_requests.remaining, max: data.free_requests.limit }) +
      (typeof data.remaining === "number" && typeof data.limit === "number" ? ` ${t("home_of_max", { remaining: currency(data.remaining), max: currency(data.limit) })}` : "");
  if (typeof data.remaining === "number" && typeof data.limit === "number") {
    const reset = data.reset ? ` ${t("home_reset_interval", { interval: data.reset })}` : "";
    return t("home_of_max", { remaining: currency(data.remaining), max: currency(data.limit) }) + reset;
  }
  if (typeof data.usage === "number") return t("home_key_used", { amount: currency(data.usage) }) + ` ${t("home_no_limit")}`;
  return t("home_usage_unavailable");
}

function describeElevenLabs(data) {
  if (data?.status !== "ok" || typeof data.used !== "number" || typeof data.limit !== "number") return t("home_usage_unavailable");
  const remaining = Math.max(0, data.limit - data.used);
  const count = new Intl.NumberFormat(getLocale()).format(remaining);
  const reset = Number.isFinite(data.resets_at) && data.resets_at > 0
    ? ` ${t("home_reset_date", { date: new Date(data.resets_at * 1000).toLocaleDateString(getLocale(), { day: "numeric", month: "long", year: "numeric" }) })}` : "";
  return t("home_characters_remaining", { n: count }) + reset;
}

const settings = $("home-api-settings");
settings.addEventListener("click", (event) => { if (event.target === settings) settings.open = false; });
document.addEventListener("keydown", (event) => { if (event.key === "Escape") settings.open = false; });
$("settings-apply").addEventListener("click", () => window.location.reload());

onUiLanguageChange(() => {
  $("interface-language").value = getInterfaceLanguage();
  if (!$("tab-home").classList.contains("hidden") && $("app-loading").classList.contains("hidden") && getLearnerId()) loadHome();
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
    $("personal-api-status").textContent = t("settings_apply_hint");
  } catch (error) {
    $("personal-api-status").textContent = error.message;
  }
});
$("personal-api-clear").addEventListener("click", () => {
  api.clearPersonalKey();
  $("personal-api-key").value = "";
  $("personal-api-status").textContent = t("api_cleared");
  $("personal-api-status").textContent = t("settings_apply_hint");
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
    $("personal-voice-status").textContent = t("settings_apply_hint");
  } catch (error) {
    $("personal-voice-status").textContent = error.message;
  }
});
$("personal-voice-clear").addEventListener("click", () => {
  api.clearPersonalVoice();
  $("personal-voice-key").value = "";
  $("personal-voice-status").textContent = t("voice_cleared");
  $("personal-voice-status").textContent = t("settings_apply_hint");
});
