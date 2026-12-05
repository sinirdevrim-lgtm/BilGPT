import streamlit as st
import google.generativeai as genai
import json
import os
import re

st.set_page_config(page_title="BilGPT", page_icon="🤖", layout="wide")

CONFIG_FILE = "ai_config.json"
AVAILABLE_MODELS = ["gemini-3.5-flash-lite", "gemini-2.5-pro"]

DEFAULT_CONFIG = {
    "bot_name": "BilGPT",
    "welcome_message": "Merhaba! Bugün sana nasıl yardımcı olabilirim?",
    "ai_enabled": True,
    "model_name": "gemini-3.5-flash-lite",
    "system_instruction": "Sen yardımcı, net ve anlaşılır bir yapay zekâ asistanısın.",
    "banned_words": [],
    "ban_mode": "block",  # "block" (engelle) veya "mask" (*** ile sansürle)
    "quick_prompts": [
        "Bugün bana ne önerebilirsin?",
        "Kısa bir özet çıkar",
        "Bana ilginç bir bilgi ver"
    ]
}

def load_config():
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                loaded = json.load(f)
                cfg = DEFAULT_CONFIG.copy()
                cfg.update(loaded)
                if cfg.get("model_name") == "gemini-2.5-flash":
                    cfg["model_name"] = "gemini-3.5-flash-lite"
                return cfg
        except Exception:
            return DEFAULT_CONFIG.copy()
    return DEFAULT_CONFIG.copy()

def save_config(cfg):
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)

if "ai_config" not in st.session_state:
    st.session_state.ai_config = load_config()

if "is_admin" not in st.session_state:
    st.session_state.is_admin = False

if "messages" not in st.session_state:
    st.session_state.messages = []

if "pending_prompt" not in st.session_state:
    st.session_state.pending_prompt = None

cfg = st.session_state.ai_config

def find_banned(text):
    return [w.strip() for w in cfg["banned_words"] if w.strip() and w.strip().lower() in text.lower()]

def censor_text(text):
    out = text
    for w in cfg["banned_words"]:
        clean_w = w.strip()
        if clean_w:
            out = re.sub(re.escape(clean_w), "***", out, flags=re.IGNORECASE)
    return out

api_key = st.secrets.get("GEMINI_API_KEY", "")
if api_key:
    genai.configure(api_key=api_key)

# --- YAN MENÜ ---
with st.sidebar:
    st.header("🧭 Menü")
    if st.session_state.is_admin:
        page = st.radio("Sayfa", ["💬 Sohbet", "🛠️ Admin Paneli"])
        st.success("Admin girişi aktif")
        if st.button("Çıkış Yap", use_container_width=True):
            st.session_state.is_admin = False
            st.rerun()
    else:
        page = "💬 Sohbet"
        st.divider()
        with st.expander("🔐 Admin Girişi"):
            u_in = st.text_input("Kullanıcı Adı")
            p_in = st.text_input("Şifre", type="password")
            if st.button("Giriş Yap",
