import { api, USE_MOCK } from "./api.js";
import { getInterfaceLanguage, getLearner, getLearnerId, isNewProfile, setInterfaceLanguage } from "./app.js";
import { onUiLanguageChange, t } from "./i18n.js";

const $ = id => document.getElementById(id);
let available = null;

function display() {
  $("home-title").textContent = t(isNewProfile() ? "home_welcome" : "home_welcome_back", { name: getLearner()?.name || "" });
  const chat = api.personalProvider() || (available?.chat.openai ? "openai" : "openrouter");
  const voice = api.personalVoice()?.provider || (available?.voice.elevenlabs ? "elevenlabs" : available?.voice.openai ? "openai" : "browser");
  $("home-chat-provider").textContent = chat === "openai" ? "OpenAI" : "OpenRouter";
  $("home-voice-provider").textContent = voice === "elevenlabs" ? "ElevenLabs" : voice === "openai" ? "OpenAI" : t("voice_browser");
  for (const [slot, name] of [["chat", chat], ["voice", voice]]) {
    const connected = (slot === "voice" && name === "browser") || !!available?.[slot]?.[name];
    const status = $(`home-${slot}-status`);
    status.textContent = available ? t(connected ? "home_connected" : "home_disconnected") : t("home_usage_loading");
    status.classList.toggle("is-offline", !!available && !connected);
    $(`home-${slot}-usage`).textContent = slot === "chat"
      ? available ? t("home_allowance", available.allowance) : t("home_usage_loading")
      : name === "browser" ? t("home_browser_free") : available ? t("home_shared_allowance") : t("home_usage_loading");
  }
  $("personal-provider").value = chat;
  $("personal-voice-provider").value = api.personalVoice()?.provider || "auto";
  for (const option of $("personal-provider").options) option.disabled = !!available && !available.chat[option.value];
  for (const option of $("personal-voice-provider").options) option.disabled = !!available && option.value !== "auto" && !available.voice[option.value];
}

export async function loadHome() {
  display();
  if (USE_MOCK) return;
  try { available = await api.providerUsage(); display(); }
  catch { $("home-chat-status").textContent = t("home_unverified"); $("home-voice-status").textContent = t("home_unverified"); }
}

const settings = $("home-api-settings");
settings.addEventListener("click", e => { if (e.target === settings) settings.open = false; });
document.addEventListener("keydown", e => { if (e.key === "Escape") settings.open = false; });
$("interface-language").addEventListener("change", e => setInterfaceLanguage(e.target.value));
$("settings-apply").addEventListener("click", () => {
  const chat = $("personal-provider").value;
  const voice = $("personal-voice-provider").value;
  if (available && (!available.chat[chat] || (voice !== "auto" && !available.voice[voice]))) {
    $("personal-api-status").textContent = t("home_unverified"); return;
  }
  api.setPersonalKey(chat);
  if (voice === "auto") api.clearPersonalVoice(); else api.setPersonalVoice(voice);
  location.reload();
});
$("personal-api-form").addEventListener("submit", e => { e.preventDefault(); $("settings-apply").click(); });
$("personal-voice-form").addEventListener("submit", e => { e.preventDefault(); $("settings-apply").click(); });
onUiLanguageChange(() => {
  $("interface-language").value = getInterfaceLanguage();
  if (!$("tab-home").classList.contains("hidden") && $("app-loading").classList.contains("hidden") && getLearnerId()) display();
});
if (USE_MOCK) $("home-api-settings").classList.add("hidden");
